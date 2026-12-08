"""The sending box's webcam, kept streaming the whole time the box runs.

One stream serves everything, because a webcam can only be opened by one
program at a time: the dashboard's live view, the letter detector
(mailbox/detector.py) and the letter photos (the sharpest recent frame, so
taking one is instant).

The detector compares every frame with a photo of the empty box, so the
picture must not change by itself. Auto exposure would darken the whole frame
when a bright card appears, so the exposure, gain, brightness and white
balance are locked, and locked again whenever the webcam drifts back to auto.
"""
from __future__ import annotations

import io
import re
import shlex
import subprocess
import threading
import time
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

LOCK_CHECK = 3  # seconds between checks that the webcam kept the locked settings


def sharpness(jpeg: bytes) -> float:
    image = Image.open(io.BytesIO(jpeg))
    image.draft("L", (480, 270))
    a = np.asarray(image.convert("L"), float)
    edges = 4 * a[1:-1, 1:-1] - a[:-2, 1:-1] - a[2:, 1:-1] - a[1:-1, :-2] - a[1:-1, 2:]
    return float(edges.var())


# ------------------------------------------------------------ exposure lock

def _v4l2(device: str, *args: str) -> str:
    done = subprocess.run(["v4l2-ctl", "-d", device, *args], capture_output=True, text=True, timeout=5)
    if done.returncode:
        raise RuntimeError((done.stderr.strip() or f"v4l2-ctl exit {done.returncode}")[-200:])
    return done.stdout


def lock_controls(device: str, exposure_ms: float, gain: int, brightness: int) -> list[dict]:
    """The webcam controls that freeze its picture, in two groups: the automatic
    modes to switch off first (the camera refuses manual values while they are
    on), then the values. Control names differ between kernels; this uses
    whichever this webcam has."""
    names = set(re.findall(r"^\s*(\w+)\s+0x[0-9a-f]+", _v4l2(device, "--list-ctrls"), re.M))
    pick = lambda *options: next((n for n in options if n in names), None)
    modes, values = {}, {}
    if name := pick("auto_exposure", "exposure_auto"):
        modes[name] = 1                                   # 1 = manual exposure
    if name := pick("white_balance_automatic", "white_balance_temperature_auto"):
        modes[name] = 0
    if name := pick("exposure_time_absolute", "exposure_absolute"):
        values[name] = round(exposure_ms * 10)            # in units of 0.1 ms
    if "gain" in names:
        values["gain"] = gain
    if "brightness" in names:
        values["brightness"] = brightness
    # as camera_controls.py sets them alongside manual exposure
    if "backlight_compensation" in names:
        values["backlight_compensation"] = 1
    if "power_line_frequency" in names:
        values["power_line_frequency"] = 2     # 60 Hz mains (US): no dark flicker bands
    return [group for group in (modes, values) if group]


def read_controls(device: str, names) -> dict:
    out = _v4l2(device, "--get-ctrl=" + ",".join(names))
    return {k.strip(): int(v) for k, v in re.findall(r"^(\w+):\s*(-?\d+)", out, re.M)}


class Camera:
    def __init__(self, device: str, size: str = "1280x720", fps: int = 30, setup: str = "", say=None,
                 lock: dict | None = None):
        self.device, self.size, self.fps, self.setup = device, size, fps, setup
        self.say = say or (lambda *args, **kwargs: None)
        self.recent: deque = deque(maxlen=20)   # (time, jpeg) of the last second or so
        self.count, self.error = 0, "starting"
        self.new = threading.Condition()
        # lock: {"exposure_ms", "gain", "brightness"}; only for a real webcam
        self.lock = lock if lock and device.startswith("/dev/") else None
        self.lock_groups: list[dict] = []
        self.locked = "not locked" if self.lock else None   # for the dashboard
        threading.Thread(target=self._run, daemon=True).start()
        if self.lock:
            threading.Thread(target=self._hold_lock, daemon=True).start()

    @property
    def streaming(self) -> bool:
        return bool(self.recent) and time.time() - self.recent[-1][0] < 3

    def latest(self) -> tuple[int, bytes | None]:
        with self.new:
            return self.count, (self.recent[-1][1] if self.recent else None)

    def wait_new(self, seen: int, timeout: float = 2.0) -> tuple[int, bytes | None]:
        """The next frame after frame number `seen` (or the same one after `timeout`)."""
        with self.new:
            self.new.wait_for(lambda: self.count > seen, timeout)
            return self.count, (self.recent[-1][1] if self.recent else None)

    def photo(self, within: float = 1.0) -> Image.Image:
        """The sharpest frame of the last `within` seconds, at full size."""
        if not self.streaming:
            raise RuntimeError(f"the camera is not streaming ({self.error})")
        now = time.time()
        frames = [jpeg for t, jpeg in list(self.recent) if now - t <= within] or [self.recent[-1][1]]
        best = max(frames, key=sharpness)
        image = Image.open(io.BytesIO(best))
        image.load()
        return image

    def view(self, mirror: bool, rotate: int, longest: int = 960) -> tuple[Image.Image, bytes] | None:
        """The latest frame turned the way the letter is processed, small enough for a browser."""
        _, jpeg = self.latest()
        if jpeg is None:
            return None
        image = Image.open(io.BytesIO(jpeg))
        image.draft("RGB", (longest, longest))
        image = image.convert("RGB")
        if mirror:
            image = ImageOps.mirror(image)
        if rotate:
            image = image.rotate(-rotate, expand=True)
        image.thumbnail((longest, longest))
        out = io.BytesIO()
        image.save(out, "JPEG", quality=80)
        return image, out.getvalue()

    # ------------------------------------------------------- exposure lock

    def _apply_lock(self):
        if not self.lock_groups:
            self.lock_groups = lock_controls(self.device, **self.lock)
        for group in self.lock_groups:
            _v4l2(self.device, "--set-ctrl=" + ",".join(f"{k}={v}" for k, v in group.items()))
        values = {k: v for group in self.lock_groups for k, v in group.items()}
        self.locked = ", ".join(f"{k} {v}" for k, v in values.items())

    def _lock_now(self, why: str = ""):
        try:
            self._apply_lock()
            self.say("camera", f"settings locked{why}: {self.locked}")
        except FileNotFoundError:
            self.locked = "v4l2-ctl is missing (sudo apt install v4l-utils); exposure NOT locked"
            self.say("camera", self.locked, "error")
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            self.locked = f"could not lock the settings ({e})"
            self.say("camera", self.locked, "error")

    def _hold_lock(self):
        """This webcam sometimes goes back to automatic exposure by itself; put it back."""
        while True:
            time.sleep(LOCK_CHECK)
            if not self.streaming or not self.lock_groups:
                continue
            want = {k: v for group in self.lock_groups for k, v in group.items()}
            try:
                now = read_controls(self.device, want)
            except (RuntimeError, OSError, subprocess.TimeoutExpired):
                continue  # the webcam is restarting; the stream loop reports that
            drifted = {k: now.get(k) for k, v in want.items() if now.get(k) != v}
            if drifted:
                self._lock_now(" again (the webcam had changed " + ", ".join(f"{k} to {v}" for k, v in drifted.items()) + ")")

    # ------------------------------------------------------------ streaming

    def _run(self):
        if self.device.startswith("file:"):
            return self._run_file(Path(self.device[5:]))
        wait = 1
        while True:
            if self.setup:  # undo exposure and gain other programs leave on the webcam
                done = subprocess.run(shlex.split(self.setup), capture_output=True, text=True, timeout=15)
                if done.returncode:
                    self.say("camera", "setup command failed: " + (done.stderr.strip()[-200:] or f"exit {done.returncode}"), "error")
            if self.lock:
                self._lock_now()
            # mjpeg2jpeg adds the tables some webcams leave out, so every frame decodes on its own
            proc = subprocess.Popen(
                ["ffmpeg", "-loglevel", "error", "-nostdin", "-f", "v4l2", "-input_format", "mjpeg",
                 "-framerate", str(self.fps), "-video_size", self.size, "-i", self.device,
                 "-c:v", "copy", "-bsf:v", "mjpeg2jpeg", "-f", "mpjpeg", "-"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            started = time.time()
            try:
                self._read(proc.stdout)
            finally:
                proc.kill()
            reason = proc.stderr.read().decode(errors="replace").strip().splitlines()
            proc.wait()
            self.error = (reason[-1] if reason else f"ffmpeg stopped (exit {proc.returncode})")[:200]
            wait = 1 if time.time() - started > 30 else min(wait * 2, 30)
            self.say("camera", f"the camera stream stopped: {self.error}. Restarting in {wait} s", "error")
            time.sleep(wait)

    def _run_file(self, path: Path):
        """A stand-in camera for trying the box on a laptop: it shows whatever picture
        is at `path`, so replacing that file is like putting something in the box."""
        stamp, jpeg = None, None
        while True:
            try:
                if path.stat().st_mtime != stamp:
                    stamp = path.stat().st_mtime
                    out = io.BytesIO()
                    Image.open(path).convert("RGB").save(out, "JPEG", quality=90)
                    jpeg = out.getvalue()
                with self.new:
                    self.recent.append((time.time(), jpeg))
                    self.count += 1
                    self.error = None
                    self.new.notify_all()
            except (OSError, ValueError) as e:  # the file is missing or half-written
                self.error = f"cannot read {path}: {e}"
            time.sleep(1 / self.fps)

    def _read(self, pipe):
        """Split ffmpeg's multipart stream into JPEG frames using each part's length header."""
        while True:
            length = None
            while True:                       # header lines, up to the blank line
                line = pipe.readline()
                if not line:
                    return                    # ffmpeg ended
                line = line.strip()
                if line.lower().startswith(b"content-length:"):
                    length = int(line.split(b":", 1)[1])
                elif not line and length is not None:
                    break
            jpeg = pipe.read(length)
            if len(jpeg) < length:
                return
            with self.new:
                self.recent.append((time.time(), jpeg))
                self.count += 1
                self.error = None
                self.new.notify_all()
