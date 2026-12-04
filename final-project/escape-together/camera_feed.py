"""Supervise a camera subprocess without blocking I2C or websocket readings."""
import json
from pathlib import Path
import subprocess
import sys
import threading
import time


class CameraFeed:
    def __init__(self):
        self.latest = {'valid': False, 'status': 'Camera idle.'}
        self.updated = 0
        self.process = None
        self.role = None
        self.stopping = threading.Event()

    def start(self, role):
        if self.role is not None:
            return
        self.role = role
        self.latest = {'valid': False, 'status': 'Starting USB camera…'}
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        while not self.stopping.is_set():
            try:
                self.process = subprocess.Popen([
                    sys.executable, '-u', str(Path(__file__).with_name('camera_worker.py')),
                    '--role', self.role, '--cache', str(Path.home()/'.cache/escape-together/models')],
                    stdout=subprocess.PIPE, text=True)
                for line in self.process.stdout:
                    try:
                        data = json.loads(line)
                        if isinstance(data, dict):
                            self.latest, self.updated = data, time.monotonic()
                    except ValueError:
                        pass
                code = self.process.wait()
                self.latest = {'valid': False, 'status': f'Camera worker exited ({code}); retrying in 10 seconds. Check sensor service logs if this repeats.'}
                self.updated = time.monotonic()
            except OSError as exc:
                self.latest = {'valid': False, 'status': f'Cannot start camera: {exc}'}
            self.stopping.wait(10)

    def snapshot(self):
        age = max(0, time.monotonic()-self.updated)
        data = dict(self.latest)
        data['ageMs'] = min(1_000_000, int(age*1000))
        if age > 1:
            data['valid'] = False
        return data

    def close(self):
        self.stopping.set()
        if self.process and self.process.poll() is None:
            self.process.terminate()
