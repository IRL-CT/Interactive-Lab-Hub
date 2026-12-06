#!/usr/bin/env python3
"""Serve the basketball scoreboard and run one timed round at a time."""

import argparse
from contextlib import closing
from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import math
from pathlib import Path
import sqlite3
from threading import Event, Lock, Thread
import time
from urllib.parse import urlsplit

from proxsensor import add_sensor_arguments, open_detector, validate_sensor_arguments


PROJECT = Path(__file__).resolve().parent
COUNTDOWN_SECONDS = 3
MAX_NAME_LENGTH = 20
ASSETS = {
    '/': ('index.html', 'text/html'),
    '/arcade.css': ('arcade.css', 'text/css'),
    '/arcade.js': ('arcade.js', 'text/javascript'),
}


class GameError(Exception):
    pass


def leaderboard(db):
    rows = db.execute('''
        SELECT id, name, score, RANK() OVER (ORDER BY score DESC) AS rank
        FROM scores ORDER BY score DESC, id ASC LIMIT 5
    ''')
    return [dict(row) for row in rows]


@dataclass
class Round:
    name: str
    starts_at: float
    ends_at: float
    score: int = 0
    result: dict | None = None


class Arcade:
    def __init__(self, db_path, duration, demo):
        self.lock = Lock()
        self.db_path = db_path
        self.duration = duration
        self.demo = demo
        self.round = None
        self.sensor_error = False
        with closing(self.connect()) as db, db:
            db.execute('''
                CREATE TABLE IF NOT EXISTS scores (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    score INTEGER NOT NULL
                )
            ''')
            self.leaders = leaderboard(db)

    def connect(self):
        db = sqlite3.connect(self.db_path)
        db.row_factory = sqlite3.Row
        return db

    def finish_if_due(self, now):
        current = self.round
        if current is None or current.result is not None or now < current.ends_at:
            return

        with closing(self.connect()) as db, db:
            entry = db.execute('INSERT INTO scores (name, score) VALUES (?, ?)',
                               (current.name, current.score))
            rank, tied = db.execute('''
                SELECT 1 + COUNT(CASE WHEN score > ? THEN 1 END),
                       COUNT(CASE WHEN score = ? THEN 1 END) > 1
                FROM scores
            ''', (current.score, current.score)).fetchone()
            leaders = leaderboard(db)

        current.result = {'id': entry.lastrowid, 'rank': rank, 'tied': bool(tied)}
        self.leaders = leaders

    def tick(self):
        with self.lock:
            self.finish_if_due(time.monotonic())

    def start(self, name):
        with self.lock:
            now = time.monotonic()
            self.finish_if_due(now)
            if self.sensor_error:
                raise GameError('Restart the arcade to reconnect the sensor.')
            if self.round is not None and self.round.result is None:
                raise GameError('A round is already in progress.')
            starts_at = now + COUNTDOWN_SECONDS
            self.round = Round(name, starts_at, starts_at + self.duration)

    def basket(self):
        with self.lock:
            now = time.monotonic()
            if self.round is not None and self.round.starts_at <= now < self.round.ends_at:
                self.round.score += 1

    def disconnect_sensor(self):
        with self.lock:
            self.sensor_error = True
            if self.round is not None and time.monotonic() < self.round.ends_at:
                self.round = None

    def snapshot(self):
        with self.lock:
            now = time.monotonic()
            self.finish_if_due(now)
            current = self.round
            state = {
                'phase': 'ready', 'seconds': self.duration, 'duration': self.duration,
                'score': 0, 'name': '', 'result': None, 'demo': self.demo,
                'leaders': self.leaders, 'sensor_error': self.sensor_error,
            }
            if current is None:
                return state

            if current.result is not None:
                phase, seconds = 'finished', 0
            elif now < current.starts_at:
                phase, seconds = 'countdown', math.ceil(current.starts_at - now)
            else:
                phase, seconds = 'playing', math.ceil(current.ends_at - now)

            return dict(state, phase=phase, seconds=seconds, score=current.score,
                        name=current.name, result=current.result)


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
        self.send_header('Content-Type', f'{content_type}; charset=utf-8')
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
                name = data.get('name', '')
                if not isinstance(name, str):
                    raise ValueError('Enter a nickname or leave it blank.')
                name = ' '.join(name.split()) or 'Guest'
                if len(name) > MAX_NAME_LENGTH:
                    raise ValueError(f'Use {MAX_NAME_LENGTH} characters or fewer.')
                try:
                    name.encode('utf-8')
                except UnicodeEncodeError as exc:
                    raise ValueError('Enter a valid nickname.') from exc
                game.start(name)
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
    parser.add_argument('--duration', type=int, default=90, help='Round length in seconds (default: 90)')
    parser.add_argument('--host', default='127.0.0.1', help='Use 0.0.0.0 to allow access on the local network')
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--db', type=Path, help='Override the local scoreboard database path')
    add_sensor_arguments(parser)
    args = parser.parse_args()
    if args.duration < 1:
        parser.error('--duration must be at least 1 second')
    validate_sensor_arguments(parser, args)

    if not args.demo:
        sensor, counter = open_detector(args)
        print(f'APDS9960 ready. Trigger >= {counter.trigger}, release <= {counter.release}.', flush=True)

    database = args.db or PROJECT / ('arcade-demo.sqlite3' if args.demo else 'arcade.sqlite3')
    game = Arcade(database, args.duration, args.demo)
    stop = Event()
    reader = None
    with ArcadeServer((args.host, args.port), game) as server:
        if not args.demo:
            reader = Thread(target=read_sensor, args=(game, sensor, counter, args.interval_ms / 1000, stop),
                            daemon=True)
            reader.start()
        local_host = '127.0.0.1' if args.host == '0.0.0.0' else args.host
        print(f'Basketball Arcade at http://{local_host}:{server.server_port}', flush=True)
        try:
            server.serve_forever(poll_interval=0.2)
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()
            if reader is not None:
                reader.join(timeout=1)


if __name__ == '__main__':
    main()
