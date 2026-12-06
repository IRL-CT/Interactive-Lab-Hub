#!/usr/bin/env python3
"""Basketball hoop proximity counter for Adafruit APDS9960 + Raspberry Pi.

Usage:
    python3 proxsensor.py --player 1
    python3 proxsensor.py --player 1 --gain 3 --trigger-delta 12
    python3 proxsensor.py --player 1 --mqtt-host 192.168.1.10

The APDS9960 is a reflected-IR proximity sensor, *not* a break beam.
A detection means an object passed close to its optical window. It does not
prove a ball travelled downward through the hoop. Position below the rim and
test against near-misses and rebounds before using for official scoring.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path


class EdgeCounter:
    """Count each proximity event once (hysteresis + rearm + cooldown)."""

    def __init__(self, trigger: int, release: int, cooldown: float, rearm_seconds: float):
        if release >= trigger:
            raise ValueError('Release threshold must be lower than trigger threshold')
        self.trigger = trigger
        self.release = release
        self.cooldown = cooldown
        self.rearm_seconds = rearm_seconds
        self.count = 0
        self.state = 'READY'
        self.last_event = -float('inf')
        self.release_started = None

    def update(self, value: int, now: float) -> bool:
        if self.state == 'READY':
            # One reading may be all we get from a fast-moving 22 mm ball.
            if value >= self.trigger and now - self.last_event >= self.cooldown:
                self.count += 1
                self.last_event = now
                self.state = 'WAITING_FOR_CLEAR'
                self.release_started = None
                return True
        else:
            # Do not count another event until the signal has really cleared.
            if value <= self.release:
                if self.release_started is None:
                    self.release_started = now
                elif now - self.release_started >= self.rearm_seconds:
                    self.state = 'READY'
                    self.release_started = None
            else:
                self.release_started = None
        return False


def calibrate(sensor, seconds: float, read_interval: float) -> tuple[float, float]:
    print(f'Calibrating for {seconds:g} seconds. Keep ALL balls and hands away from sensor...')
    deadline = time.monotonic() + seconds
    readings = []
    while time.monotonic() < deadline:
        readings.append(int(sensor.proximity))
        time.sleep(read_interval)
    if len(readings) < 10:
        raise RuntimeError('Insufficient calibration samples')
    baseline = statistics.median(readings)
    sorted_values = sorted(readings)
    p05 = sorted_values[int((len(sorted_values) - 1) * 0.05)]
    p95 = sorted_values[int((len(sorted_values) - 1) * 0.95)]
    noise_span = p95 - p05
    print(f'Empty-hoop baseline: {baseline:g}; empty-hoop 5-95% range: {p05}-{p95}')
    return float(baseline), float(noise_span)


def connect_mqtt(host: str):
    try:
        import paho.mqtt.client as mqtt
    except ImportError as exc:
        raise RuntimeError('For MQTT, run: pip install paho-mqtt') from exc
    try:
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    except AttributeError:
        client = mqtt.Client()
    client.connect(host, 1883, keepalive=60)
    client.loop_start()
    return client


def add_sensor_arguments(parser):
    parser.add_argument('--gain', type=int, choices=[0, 1, 2, 3], default=2,
                        help='Sensor IR gain: 0=1x, 1=2x, 2=4x, 3=8x; higher may saturate')
    parser.add_argument('--calibrate-seconds', type=float, default=2.5)
    parser.add_argument('--interval-ms', type=float, default=5.0,
                        help='Requested time between polls, actual sensor rate may be slower')
    parser.add_argument('--trigger-delta', type=float, default=18.0,
                        help='Minimum rise above baseline to count a pass')
    parser.add_argument('--release-delta', type=float, default=7.0,
                        help='Lower threshold above baseline to reset detector')
    parser.add_argument('--min-trigger', type=float, default=25.0,
                        help='Lowest allowed trigger value')
    parser.add_argument('--cooldown-ms', type=float, default=500.0,
                        help='Ignore re-triggers from one ball during this period')
    parser.add_argument('--rearm-ms', type=float, default=35.0,
                        help='Require sensor to be clear for this long before rearming')


def validate_sensor_arguments(parser, args):
    if args.interval_ms <= 0 or args.calibrate_seconds < 0.2:
        parser.error('interval-ms must be positive and calibration at least 0.2 seconds')
    if args.release_delta >= args.trigger_delta:
        parser.error('release-delta must be lower than trigger-delta')


def open_detector(args):
    """Calibrate the APDS9960 and return it with a configured edge counter."""
    # Hardware imports are kept in main so EdgeCounter can be unit tested on a laptop.
    try:
        import board
        from adafruit_apds9960.apds9960 import APDS9960
    except ImportError as exc:
        raise SystemExit('Missing sensor libraries. In your Pi venv: '
                         'pip install adafruit-circuitpython-apds9960') from exc

    try:
        sensor = APDS9960(board.I2C())
        sensor.enable_gesture = False
        sensor.proximity_gain = args.gain
        sensor.enable_proximity = True
    except (OSError, ValueError, RuntimeError) as exc:
        raise SystemExit('Cannot initialize APDS9960. Check I2C, address 0x39, '
                         f'power and wiring. Details: {exc}') from exc

    sleep_s = args.interval_ms / 1000.0
    baseline, noise = calibrate(sensor, args.calibrate_seconds, sleep_s)
    trigger = int(min(255, max(args.min_trigger, baseline + args.trigger_delta,
                               baseline + 3 * noise)))
    release = int(min(254, max(0.0, baseline + args.release_delta)))
    if release >= trigger or baseline > 230:
        raise SystemExit('Baseline is too high or threshold invalid. Move the sensor '
                         'away from the rim/net, reduce --gain, then retry.')

    counter = EdgeCounter(trigger, release,
                          cooldown=args.cooldown_ms / 1000.0,
                          rearm_seconds=args.rearm_ms / 1000.0)
    return sensor, counter


def main(argv=None):
    parser = argparse.ArgumentParser(description='APDS9960 basketball hoop event counter')
    parser.add_argument('--player', type=int, default=1)
    add_sensor_arguments(parser)
    parser.add_argument('--status-ms', type=float, default=125.0,
                        help='How often to print a reading to the terminal')
    parser.add_argument('--csv', type=Path, help='Optional CSV file to record sensor values')
    parser.add_argument('--mqtt-host', help='Optional MQTT broker IP / hostname')
    parser.add_argument('--publish-as-score', action='store_true',
                        help='Publish basket_scored instead of provisional possible_basket')
    args = parser.parse_args(argv)

    validate_sensor_arguments(parser, args)
    if args.player < 1:
        parser.error('--player must be >= 1')

    sensor, counter = open_detector(args)
    sleep_s = args.interval_ms / 1000.0
    trigger, release = counter.trigger, counter.release
    print(f'Player {args.player}: TRIGGER >= {trigger}, RESET <= {release}; '
          f'gain={2 ** args.gain}x')
    print('Throw balls through the hoop. Press Ctrl+C to stop.')

    mqtt = connect_mqtt(args.mqtt_host) if args.mqtt_host else None
    output = None
    log = None
    if args.csv:
        output = args.csv.open('w', newline='', encoding='utf-8')
        log = csv.writer(output)
        log.writerow(['timestamp', 'seconds', 'proximity', 'trigger', 'release',
                      'state', 'count', 'event'])

    begin = time.monotonic()
    last_status = begin - 1.0
    total_samples = 0
    try:
        while True:
            now = time.monotonic()
            value = int(sensor.proximity)
            total_samples += 1
            detected = counter.update(value, now)
            if detected:
                event_name = 'basket_scored' if args.publish_as_score else 'possible_basket'
                payload = {
                    'event': event_name,
                    'player': args.player,
                    'score': counter.count,
                    'sensor': 'apds9960',
                    'proximity': value,
                    'timestamp': datetime.now(timezone.utc).isoformat(timespec='milliseconds'),
                }
                print(f'\n🏀  POSSIBLE BASKET! Player {args.player} — '
                      f'{counter.count}  (proximity={value})', flush=True)
                if mqtt:
                    mqtt.publish(f'IDD/basketball/players/{args.player}/events',
                                 json.dumps(payload), qos=1)
            if log:
                log.writerow([datetime.now(timezone.utc).isoformat(timespec='milliseconds'),
                              f'{now-begin:.4f}', value, trigger, release,
                              counter.state, counter.count, int(detected)])
            if now - last_status >= args.status_ms / 1000.0:
                elapsed = max(0.001, now - begin)
                print(f'Proximity: {value:3d} | On >= {trigger:3d} | '
                      f'Off <= {release:3d} | {counter.state:17s} | '
                      f'Score: {counter.count} | poll ~{total_samples/elapsed:.0f}/s',
                      flush=True)
                last_status = now
            time.sleep(sleep_s)
    except KeyboardInterrupt:
        print(f'\nFinal count for player {args.player}: {counter.count}')
    finally:
        if output:
            output.close()
        if mqtt:
            mqtt.loop_stop()
            mqtt.disconnect()


if __name__ == '__main__':
    main()
