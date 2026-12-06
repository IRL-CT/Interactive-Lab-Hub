#!/usr/bin/env python3
"""Camera gestures for MMM-LilyMirror:
thumbs up = button A, thumbs down = button B, open palm = button C, fist = button D.

Uses MediaPipe hand landmarks, the same as Lab 5's hand_pose.py. Runs in the
Lab 5 venv, which already has mediapipe and opencv:

    "/home/pi/Interactive-Lab-Hub/Lab 5/.venv/bin/python" gesture_listener.py --debug

Works with a USB webcam or the Pi ribbon camera. If no camera is connected it
waits and checks again every few seconds, so the camera can be plugged in later.

JSON lines on stdout for node_helper.js (same messages as mirror_hw.py's buttons):
    -> {"type":"button","button":"A"}
    -> {"type":"status","message":"..."}
"""

import argparse
import glob
import json
import math
import os
import sys
import time

WIDTH, HEIGHT = 320, 240  # small frames keep MediaPipe fast on the Pi


def emit(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def status(msg):
    emit({"type": "status", "message": f"gesture: {msg}"})


# ── camera ──────────────────────────────────────────────────────────
class Camera:
    """USB webcam via OpenCV, or the Pi ribbon camera via picamera2."""

    def __init__(self, cv2, which):
        self.cv2, self.cap, self.pi, self.name = cv2, None, None, None
        if which in ("auto", "usb") and self._open_usb():
            return
        if which in ("auto", "pi") and self._open_pi():
            return
        raise RuntimeError("no camera found")

    def _open_usb(self):
        # USB cameras are uvcvideo devices; skip the Pi 5's internal ISP nodes
        for dev in sorted(glob.glob("/dev/video*"), key=lambda d: int(d[10:] or 0)):
            driver = os.path.realpath(f"/sys/class/video4linux/{dev[5:]}/device/driver")
            if os.path.basename(driver) != "uvcvideo":
                continue
            cap = self.cv2.VideoCapture(dev, self.cv2.CAP_V4L2)
            if cap.isOpened():
                cap.set(self.cv2.CAP_PROP_FRAME_WIDTH, WIDTH * 2)
                cap.set(self.cv2.CAP_PROP_FRAME_HEIGHT, HEIGHT * 2)
                cap.set(self.cv2.CAP_PROP_BUFFERSIZE, 1)
                if cap.read()[0]:
                    self.cap, self.name = cap, f"USB camera {dev}"
                    return True
            cap.release()
        return False

    def _open_pi(self):
        try:
            try:
                from picamera2 import Picamera2
            except ImportError:  # it's installed for the system python, not the venv
                sys.path.append("/usr/lib/python3/dist-packages")
                from picamera2 import Picamera2
            if not Picamera2.global_camera_info():
                return False
            self.pi = Picamera2()
            self.pi.configure(self.pi.create_preview_configuration(
                main={"size": (WIDTH * 2, HEIGHT * 2), "format": "RGB888"}))
            self.pi.start()
            self.name = "Pi camera"
            return True
        except Exception:  # noqa: BLE001
            self.pi = None
            return False

    def read_rgb(self):
        """Returns an RGB frame or None if the camera went away."""
        if self.pi is not None:
            # picamera2's "RGB888" is BGR in memory
            return self.cv2.cvtColor(self.pi.capture_array(), self.cv2.COLOR_BGR2RGB)
        ok, frame = self.cap.read()
        return self.cv2.cvtColor(frame, self.cv2.COLOR_BGR2RGB) if ok else None

    def close(self):
        try:
            if self.pi is not None:
                self.pi.stop()
                self.pi.close()
            elif self.cap is not None:
                self.cap.release()
        except Exception:  # noqa: BLE001
            pass


# ── gesture ─────────────────────────────────────────────────────────
WRIST = 0
THUMB = (2, 3, 4)  # MCP, IP, tip
FINGERS = ((5, 6, 8), (9, 10, 12), (13, 14, 16), (17, 18, 20))  # MCP, PIP, tip


def classify(lm):
    """'up', 'down', 'palm', 'fist' or None from 21 hand landmarks (x, y in 0..1, y grows downward)."""
    d = lambda a, b: math.hypot(lm[a][0] - lm[b][0], lm[a][1] - lm[b][1])  # noqa: E731
    size = d(WRIST, 9)  # wrist to middle-finger knuckle
    if size < 1e-3:
        return None

    # open palm: all four fingers straight and pointing up, thumb out to the side
    straight = all(d(tip, WRIST) > d(pip, WRIST) * 1.15 and lm[tip][1] < lm[pip][1] < lm[mcp][1]
                   for mcp, pip, tip in FINGERS)
    if straight and lm[12][1] < lm[WRIST][1] - size and d(4, 5) > 0.35 * size:
        return "palm"

    # the other four fingers must be curled into a fist
    for mcp, pip, tip in FINGERS:
        if d(tip, WRIST) > d(pip, WRIST) * 1.05:
            return None

    # thumb must be stretched out and pointing mostly straight up or down
    mcp, ip, tip = THUMB
    if d(tip, mcp) < 0.6 * size:
        return None
    dx, dy = lm[tip][0] - lm[mcp][0], lm[tip][1] - lm[mcp][1]
    vertical = dy / (math.hypot(dx, dy) + 1e-6)
    others = [p[1] for i, p in enumerate(lm) if i not in THUMB]
    margin = 0.15 * size
    if vertical < -0.7 and lm[tip][1] < min(others) - margin:
        return "up"
    if vertical > 0.7 and lm[tip][1] > max(others) + margin:
        return "down"
    return None


def classify_all(lm):
    """classify(), plus a closed fist: all four fingers curled and the thumb
    folded in against them (not sticking up or down)."""
    g = classify(lm)
    if g:
        return g
    d = lambda a, b: math.hypot(lm[a][0] - lm[b][0], lm[a][1] - lm[b][1])  # noqa: E731
    size = d(WRIST, 9)
    if size < 1e-3:
        return None
    curled = all(d(tip, WRIST) < d(pip, WRIST) for mcp, pip, tip in FINGERS)
    thumb_in = min(d(4, 6), d(4, 10), d(4, 5)) < 0.55 * size
    return "fist" if curled and thumb_in else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--camera", default="auto", choices=["auto", "usb", "pi"])
    ap.add_argument("--hold", type=float, default=0.5, help="seconds the gesture must be held")
    ap.add_argument("--cooldown", type=float, default=1.5, help="seconds before the next gesture counts")
    ap.add_argument("--fps", type=float, default=12, help="max frames per second to analyse")
    ap.add_argument("--debug", action="store_true", help="print what it sees")
    args = ap.parse_args()

    try:
        import cv2
        import mediapipe as mp
    except Exception as e:  # noqa: BLE001
        status(f"disabled – missing package ({e}); use the Lab 5 venv python")
        return

    hands = mp.solutions.hands.Hands(static_image_mode=False, max_num_hands=1, model_complexity=0,
                                     min_detection_confidence=0.6, min_tracking_confidence=0.5)
    waiting_said = False
    while True:
        try:
            cam = Camera(cv2, args.camera)
        except RuntimeError:
            if not waiting_said:
                status("no camera yet – thumbs up/down will start when one is plugged in")
                waiting_said = True
            time.sleep(5)
            continue
        status(f"watching for thumbs up (A) / thumbs down (B) / open palm (C) / fist (D) on {cam.name}")
        waiting_said = False

        current, since, last_fire, held = None, 0.0, 0.0, False
        min_dt = 1.0 / args.fps
        while True:
            t0 = time.monotonic()
            frame = cam.read_rgb()
            if frame is None:
                status("camera disconnected")
                cam.close()
                break
            frame = cv2.resize(frame, (WIDTH, HEIGHT))
            res = hands.process(frame)
            g = None
            if res.multi_hand_landmarks:
                g = classify_all([(p.x, p.y) for p in res.multi_hand_landmarks[0].landmark])

            now = time.monotonic()
            if g != current:
                current, since, held = g, now, False
                if args.debug:
                    print(f"sees: {g}", file=sys.stderr, flush=True)
            elif g and not held and now - since >= args.hold and now - last_fire >= args.cooldown:
                emit({"type": "button", "button": {"up": "A", "down": "B", "palm": "C", "fist": "D"}[g]})
                last_fire, held = now, True  # lower the hand before it counts again

            spare = min_dt - (time.monotonic() - t0)
            if spare > 0:
                time.sleep(spare)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
