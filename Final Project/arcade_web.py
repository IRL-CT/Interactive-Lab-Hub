#!/usr/bin/env python3
"""Serve the basketball scoreboard and run one timed round at a time."""

import argparse
from contextlib import closing
from dataclasses import dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import math
from pathlib import Path
from queue import Queue
import re
from shutil import which
import sqlite3
from threading import Event, Lock, Thread
import time
from urllib.parse import urlsplit

from arcade_audio import (
    CLIPS, COUNTDOWN_SECONDS, INTRO_LEAD_SECONDS, browser_cue, play_speaker_cues, round_cues,
)
from arcade_motor import run_motor
from arcade_oled import OLED_MODELS, run_oled
from proxsensor import add_sensor_arguments, open_detector, validate_sensor_arguments


PROJECT = Path(__file__).resolve().parent
ROUND_SECONDS = 45
DEFAULT_OLED_MODEL = '0.91'
MAX_NAME_LENGTH = 20
NETID_FORMAT = re.compile(r'[A-Za-z0-9]{1,20}')
ASSETS = {
    '/': ('index.html', 'text/html'),
    '/arcade.css': ('arcade.css', 'text/css'),
    '/arcade.js': ('arcade.js', 'text/javascript'),
    **{f'/audio/{clip}.wav': (f'audio/{clip}.wav', 'audio/wav') for clip in CLIPS},
}


class GameError(Exception):
    pass


def prepare_scores(db):
    db.execute('BEGIN IMMEDIATE')
    columns = {column['name'] for column in db.execute('PRAGMA table_info(scores)')}
    if columns and 'netid' not in columns:
        # Older scores have no NetID to match to a player. Keep them as an archive.
        db.execute('ALTER TABLE scores RENAME TO scores_before_netid')
    db.execute('''
        CREATE TABLE IF NOT EXISTS scores (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            score INTEGER NOT NULL,
            netid TEXT NOT NULL UNIQUE
        )
    ''')


def leaderboard(db):
    rows = db.execute('''
        SELECT id, name, netid, score, RANK() OVER (ORDER BY score DESC) AS rank
        FROM scores ORDER BY score DESC, id ASC LIMIT 5
    ''')
    return [dict(row) for row in rows]


@dataclass
class Round:
    name: str
    netid: str
    starts_at: float
    ends_at: float
    score: int = 0
    result: dict | None = None
    motor_stop: Event = field(default_factory=Event)
    audio_stop: Event = field(default_factory=Event)
    audio_cues: list[tuple[float, str]] = field(init=False)
    basket_sounds: Queue = field(default_factory=Queue)

    def __post_init__(self):
        self.audio_cues = round_cues(self.starts_at, self.ends_at)


class Arcade:
    def __init__(self, db_path, duration, demo, motor=None, speaker=None):
        self.lock = Lock()
        self.db_path = db_path
        self.duration = duration
        self.demo = demo
        self.round = None
        self.sensor_error = False
        self.motor_error = False
        self.motor = motor
        self.motor_thread = None
        self.speaker = speaker
        self.speaker_thread = None
        self.shutting_down = False
        with closing(self.connect()) as db, db:
            prepare_scores(db)
            self.leaders = leaderboard(db)

    def connect(self):
        db = sqlite3.connect(self.db_path)
        db.row_factory = sqlite3.Row
        return db

    def finish_if_due(self, now):
        current = self.round
        if current is None or current.result is not None or now < current.ends_at:
            return

        current.motor_stop.set()
        with closing(self.connect()) as db, db:
            db.execute('''
                INSERT INTO scores (name, score, netid) VALUES (?, ?, ?)
                ON CONFLICT (netid) DO UPDATE SET name = excluded.name, score = excluded.score
                WHERE excluded.score > scores.score
            ''', (current.name, current.score, current.netid))
            player_id, best_score = db.execute('SELECT id, score FROM scores WHERE netid = ?',
                                               (current.netid,)).fetchone()
            rank, tied = db.execute('''
                SELECT 1 + COUNT(CASE WHEN score > ? THEN 1 END),
                       COUNT(CASE WHEN score = ? THEN 1 END) > 1
                FROM scores
            ''', (best_score, best_score)).fetchone()
            leaders = leaderboard(db)

        current.result = {'id': player_id, 'rank': rank, 'tied': bool(tied), 'best_score': best_score}
        self.leaders = leaders

    def tick(self):
        with self.lock:
            self.finish_if_due(time.monotonic())

    def start(self, name, netid):
        with self.lock:
            if self.shutting_down:
                raise GameError('The arcade is shutting down.')
            self.finish_if_due(time.monotonic())
            if self.sensor_error:
                raise GameError('Restart the arcade to reconnect the sensor.')
            if self.motor_error:
                raise GameError('Check the hoop motor connection, then restart the arcade.')
            if self.round is not None and self.round.result is None:
                raise GameError('A round is already in progress.')
            if self.motor_thread is not None and self.motor_thread.is_alive():
                raise GameError('The hoop is still stopping. Try again in a moment.')

            starts_at = time.monotonic() + INTRO_LEAD_SECONDS + COUNTDOWN_SECONDS
            current = self.round = Round(name, netid, starts_at, starts_at + self.duration)
            if self.speaker is not None:
                self.speaker_thread = Thread(target=play_speaker_cues,
                                             args=(self.speaker, current.audio_cues, current.audio_stop,
                                                   current.basket_sounds))
                self.speaker_thread.start()
            if self.motor is not None:
                self.motor_thread = Thread(target=self.move_hoop, args=(current,))
                self.motor_thread.start()

    def move_hoop(self, current):
        if current.motor_stop.wait(max(0, current.starts_at - time.monotonic())):
            return
        try:
            self.motor(current.motor_stop, current.ends_at)
        except Exception:
            logging.exception('Hoop motor failed')
            with self.lock:
                self.motor_error = True
                self.cancel_active_round()

    def cancel_active_round(self):
        if self.round is not None and time.monotonic() < self.round.ends_at:
            self.round.motor_stop.set()
            self.round.audio_stop.set()
            self.round = None

    def shutdown(self):
        with self.lock:
            self.shutting_down = True
            if self.round is not None:
                self.round.motor_stop.set()
                self.round.audio_stop.set()
        if self.speaker_thread is not None:
            self.speaker_thread.join()
        if self.motor_thread is not None:
            self.motor_thread.join()

    def basket(self):
        with self.lock:
            now = time.monotonic()
            if self.round is not None and self.round.starts_at <= now < self.round.ends_at:
                self.round.score += 1
                if self.speaker is not None:
                    self.round.basket_sounds.put_nowait(None)

    def disconnect_sensor(self):
        with self.lock:
            self.sensor_error = True
            self.cancel_active_round()

    def snapshot(self):
        with self.lock:
            now = time.monotonic()
            self.finish_if_due(now)
            current = self.round
            state = {
                'phase': 'ready', 'seconds': self.duration, 'duration': self.duration,
                'score': 0, 'name': '', 'result': None, 'demo': self.demo,
                'leaders': self.leaders, 'sensor_error': self.sensor_error, 'motor_error': self.motor_error,
                'browser_audio': self.speaker is None, 'audio_cue': None,
            }
            if current is None:
                return state

            if current.result is not None:
                phase, seconds = 'finished', 0
            elif now < current.starts_at:
                phase, seconds = 'countdown', min(COUNTDOWN_SECONDS, math.ceil(current.starts_at - now))
            else:
                phase, seconds = 'playing', math.ceil(current.ends_at - now)

            return dict(state, phase=phase, seconds=seconds, score=current.score,
                        name=current.name, result=current.result,
                        audio_cue=browser_cue(current.audio_cues, now) if self.speaker is None else None)


def read_sensor(game, sensor, counter, interval, stop):
    try:
        while not stop.is_set():
            value = int(sensor.proximity)
            if counter.update(value, time.monotonic()):
                game.basket()
            stop.wait(interval)
    except (OSError, RuntimeError, ValueError):
        logging.exception('Lost connection to the APDS9960')
        game.disconnect_sensor()


class ArcadeServer(ThreadingHTTPServer):
    def __init__(self, address, game):
        super().__init__(address, ArcadeHandler)
        self.game = game
        self.storage_error = False

    def service_actions(self):
        # Close out the round even if everyone closes the browser.
        try:
            self.game.tick()
            self.storage_error = False
        except sqlite3.Error:
            if not self.storage_error:
                logging.exception('Could not save the completed round')
            self.storage_error = True


class ArcadeHandler(BaseHTTPRequestHandler):
    def send_bytes(self, status, data, content_type):
        self.send_response(status)
        if content_type.startswith('text/'):
            content_type += '; charset=utf-8'
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, status, data):
        self.send_bytes(status, json.dumps(data).encode('utf-8'), 'application/json')

    def send_state(self):
        self.send_json(HTTPStatus.OK, self.server.game.snapshot())

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/api/state':
            try:
                self.send_state()
            except sqlite3.Error:
                self.send_json(HTTPStatus.SERVICE_UNAVAILABLE, {'error': 'Score storage is unavailable.'})
        elif path in ASSETS:
            filename, content_type = ASSETS[path]
            self.send_bytes(HTTPStatus.OK, (PROJECT / 'web' / filename).read_bytes(), content_type)
        else:
            self.send_error(HTTPStatus.NOT_FOUND)

    def read_json_object(self):
        if self.headers.get_content_type() != 'application/json':
            raise ValueError('Send a JSON object.')
        length = int(self.headers.get('Content-Length', '0'))
        if not 0 < length <= 1024:
            raise ValueError('Invalid request size.')
        data = json.loads(self.rfile.read(length))
        if not isinstance(data, dict):
            raise ValueError('Send a JSON object.')
        return data

    def do_POST(self):
        game = self.server.game
        path = urlsplit(self.path).path
        if path != '/api/start' and (path != '/api/demo/basket' or not game.demo):
            self.send_json(HTTPStatus.NOT_FOUND, {'error': 'Unknown action.'})
            return

        try:
            data = self.read_json_object()
            if path == '/api/start':
                name = data.get('name')
                if not isinstance(name, str) or not name.strip():
                    raise ValueError('Enter a nickname.')
                name = ' '.join(name.split())
                if len(name) > MAX_NAME_LENGTH:
                    raise ValueError(f'Use {MAX_NAME_LENGTH} characters or fewer.')
                try:
                    name.encode('utf-8')
                except UnicodeEncodeError as exc:
                    raise ValueError('Enter a valid nickname.') from exc
                netid = data.get('netid')
                if not isinstance(netid, str) or not NETID_FORMAT.fullmatch(netid.strip()):
                    raise ValueError('Enter a NetID with 1–20 letters or digits.')
                game.start(name, netid.strip().lower())
            else:
                game.basket()
            self.send_state()
        except json.JSONDecodeError:
            self.send_json(HTTPStatus.BAD_REQUEST, {'error': 'Send valid JSON.'})
        except ValueError as exc:
            self.send_json(HTTPStatus.BAD_REQUEST, {'error': str(exc)})
        except GameError as exc:
            self.send_json(HTTPStatus.CONFLICT, {'error': str(exc)})
        except sqlite3.Error:
            self.send_json(HTTPStatus.SERVICE_UNAVAILABLE, {'error': 'Score storage is unavailable.'})

    def log_request(self, code='-', size='-'):
        if self.path != '/api/state' or code != HTTPStatus.OK:
            super().log_request(code, size)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--demo', action='store_true', help='Use a browser button in place of the sensor')
    audio = parser.add_mutually_exclusive_group()
    audio.add_argument('--speaker', action='store_true', help='Require Pi speaker playback through aplay')
    audio.add_argument('--browser-audio', action='store_true', help='Play audio on the device that starts the round')
    parser.add_argument('--oled', choices=(*OLED_MODELS, 'off'),
                        help='OLED model for timer and score (hardware default: 0.91, demo default: off)')
    parser.add_argument('--oled-address', type=str.lower, choices=('0x3c', '0x3d'),
                        help='Use this I2C address instead of the OLED model default')
    parser.add_argument('--duration', type=int, default=ROUND_SECONDS,
                        help='Round length in seconds (default: %(default)s)')
    parser.add_argument('--host', default='127.0.0.1', help='Use 0.0.0.0 to allow access on the local network')
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--db', type=Path, help='Override the local scoreboard database path')
    add_sensor_arguments(parser)
    args = parser.parse_args()
    if args.duration < 1:
        parser.error('--duration must be at least 1 second')
    speaker = None if args.browser_audio else which('aplay')
    if args.speaker and speaker is None:
        parser.error('--speaker requires aplay (install alsa-utils)')
    oled_model = args.oled or ('off' if args.demo else DEFAULT_OLED_MODEL)
    if args.oled_address is not None and oled_model == 'off':
        parser.error('--oled-address requires an enabled OLED')
    validate_sensor_arguments(parser, args)

    if not args.demo:
        sensor, counter = open_detector(args)
        print(f'APDS9960 ready. Trigger >= {counter.trigger}, release <= {counter.release}.', flush=True)

    database = args.db or PROJECT / ('arcade-demo.sqlite3' if args.demo else 'arcade.sqlite3')
    game = Arcade(database, args.duration, args.demo, motor=None if args.demo else run_motor,
                  speaker=speaker)
    stop = Event()
    reader = None
    oled = None
    with ArcadeServer((args.host, args.port), game) as server:
        if not args.demo:
            reader = Thread(target=read_sensor, args=(game, sensor, counter, args.interval_ms / 1000, stop),
                            daemon=True)
            reader.start()
        if oled_model != 'off':
            address = int(args.oled_address, 16) if args.oled_address is not None else None
            oled = Thread(target=run_oled, args=(oled_model, address, game.snapshot, stop), daemon=True)
            oled.start()
        local_host = '127.0.0.1' if args.host == '0.0.0.0' else args.host
        print(f'Basketball Arcade at http://{local_host}:{server.server_port}', flush=True)
        print('Audio output: Pi speaker (aplay)' if speaker else 'Audio output: browser', flush=True)
        try:
            server.serve_forever(poll_interval=0.2)
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()
            game.shutdown()
            if reader is not None:
                reader.join(timeout=1)
            if oled is not None:
                oled.join(timeout=1)


if __name__ == '__main__':
    main()
