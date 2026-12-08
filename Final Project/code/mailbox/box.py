"""One mailbox: watches for letters, photographs and sends them, prints the ones it receives.

    python -m mailbox.box            then open http://<this-pi>:8765/ for the dashboard

Sending:    letter detected -> 2 s to settle -> photo -> clean-up -> send -> trapdoor
            (the letter detector decides when, or a door sensor does: box.trigger)
Receiving:  letter arrives -> print -> flag up -> collected -> flag down
            (with paper.watch a camera on the printer's paper exit raises the flag
            as the print comes out, and lowers it once the print is taken out)

With the camera trigger the sending box also serves the letter detector's page
(detector.port, 8080), where the empty box is calibrated once and reused at
every start. Until it is, nothing happens by itself. The paper watch has a page
like it (paper.port, 8081) for the printer's exit. Every step is recorded so
the dashboard can show what the box is doing.
"""
from __future__ import annotations

import argparse
import hmac
import io
import json
import logging
import queue
import shlex
import socket
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from PIL import Image

from . import camera, config, hardware, letter
from .printer import Printer, PrinterError, test_page

log = logging.getLogger("box")
MAX_BYTES = 10 * 1024 * 1024
PRINT_RETRY = 30    # seconds between attempts while the printer is unreachable
OUTBOX_RETRY = 60   # seconds between attempts while the other box is unreachable
LINK_CHECK = 10     # seconds between checks that the other box answers
DISPENSED_SHOW = 6  # seconds the detector page shows "Letter Dispensed"

STEPS = {
    "sender": [("door", "Door opened"), ("closed", "Door closed"), ("capture", "Photo taken"),
               ("process", "Letter cleaned up"), ("send", "Sent to the other box"),
               ("drop", "Card dropped")],
    "receiver": [("received", "Letter received"), ("print", "Printed"), ("flag", "Flag raised"),
                 ("collected", "Collected")],
}
CAMERA_STEPS = {"door": "Letter seen", "closed": "Settled"}  # when the camera is the trigger

CALIBRATION = {"camera_view": "Camera angle", "empty_box": "Empty box", "empty_printer": "Printer paper exit"}
REST = {"trapdoor": "closed", "flag": "down"}  # where each servo waits


class Busy(Exception):
    pass


class Box:
    def __init__(self, cfg: dict, config_path: str = "mailbox.toml"):
        self.cfg, b, self.config_path = cfg, cfg["box"], config_path
        self.name = b["name"] or socket.gethostname()
        self.sends, self.receives = b["role"] in ("sender", "both"), b["role"] in ("receiver", "both")
        self.armed, self.token, self.peer = b["armed"], b["token"], b["peer_url"].rstrip("/")
        self.dir = Path(b["state_dir"])
        self.outbox, self.inbox = self.dir / "outbox", self.dir / "inbox"
        for d in (self.outbox / "sent", self.inbox / "printed"):
            d.mkdir(parents=True, exist_ok=True)

        self.state = threading.RLock()   # guards everything the dashboard reads
        self.working = threading.Lock()  # one photo/send cycle at a time
        self.events, self.letters = deque(maxlen=400), deque(maxlen=30)
        self.runs = {flow: None for flow in STEPS}
        self.link = {"ok": None, "detail": "not checked yet" if self.peer else "no other box set"}
        self.printing = {"ok": None, "detail": "not used yet"}
        self.print_jobs: queue.Queue = queue.Queue()

        c = cfg["camera"]
        device = c["device"] or c["live_device"]
        self.paper_watch = self.receives and cfg["paper"]["watch"]
        lock = {k: c[k] for k in ("exposure_ms", "gain", "brightness")} if c["lock_exposure"] else None
        self.camera = (camera.Camera(device, c["size"], c["fps"], c["setup_command"], self.say, lock)
                       if device and (self.sends or self.paper_watch) else None)
        self.trigger = b["trigger"]
        if self.sends and self.trigger == "camera" and not self.camera:
            self.say("box", "box.trigger is 'camera' but camera.device is not set; the door starts letters instead", "error")
            self.trigger = "door"
        self.detector = self.detector_server = None
        if self.sends and self.trigger == "camera":
            from . import detector  # needs OpenCV, which only the camera trigger and paper watch use
            self.detector, self.detector_server = detector.start(self.camera, cfg, self.dir / "null_scene.jpg")
            detector.STATUS_HOOKS.append(self.dispense_status)
        # The paper watch (receiving box): the flag follows the print at the printer's exit
        self.flag_lock = threading.RLock()  # printing, the paper watch and the dashboard all move the flag
        self.print_active = False           # a letter is printing right now
        self.flag_handled = True            # the flag went up (or was left alone) for the latest letter
        self.paper_seen = False             # the paper camera saw the latest letter's print
        self.paper_area = 0                 # changed pixels at the printer right now
        self.paper_base = 0                 # ... when the latest letter started printing
        self.paper_peak = 0                 # ... at most, since then
        self.printed_at = 0.0
        self.paper_state = {"state": "starting", "detail": ""}
        self.paper = self.paper_server = None
        if self.paper_watch:
            self.start_paper_watch()
        self.watching = {"state": "starting", "detail": ""}
        self.handled_event = 0          # the detector's last letter that has been dealt with
        self.dispensed_at, self.dispense_count = None, 0
        self.view_info: dict = {}
        self.calib = {"camera_view": False}
        self.calibrated_at = None

        self.door = hardware.Door(cfg["door"])
        self.led = hardware.Led(cfg["led"])
        t, f = cfg["trapdoor"], cfg["flag"]
        self.trapdoor = hardware.Servo(t, {"closed": t["closed_angle"], "open": t["open_angle"]},
                                       remote=self.remote_servo("trapdoor") if self.peer else None)
        self.flag = hardware.Servo(f, {"down": f["down_angle"], "up": f["up_angle"]},
                                   remote=self.remote_servo("flag") if self.peer else None)
        self.door_open, self.flag_up, self.waiting = self.door.is_open(), False, False
        for name, part in (("door", self.door), ("light", self.led), ("trapdoor", self.trapdoor), ("flag", self.flag)):
            self.say(name, part.fault or f"using the {part.kind} driver", "error" if part.fault else "info")
        for name, servo in (("trapdoor", self.trapdoor), ("flag", self.flag)):
            if servo.kind != "remote":  # start from a known place; a remote one is moved by its own box
                servo.go(REST[name])
                self.say(name, f"{REST[name]} ({servo.where()})", "error" if servo.fault else "info")
        self.light(self.rest_light())
        todo = [p for p in self.calibration_needed() if not self.calib_done()[p]]
        if set(todo) - {"empty_printer"}:
            self.say("calibration", "needed before anything happens by itself: "
                     + ", ".join(CALIBRATION[p].lower() for p in todo if p != "empty_printer"))
        if "empty_printer" in todo:
            self.say("calibration", f"the printer's paper exit is not learned yet (paper page, port {cfg['paper']['port']}); "
                     "until it is, the flag goes up after printing")

    def start_paper_watch(self):
        """The paper watch's detector and page, on this box's camera."""
        why_not = ("camera.device is not set" if not self.camera
                   else "the camera already watches the box for letters (box.trigger = \"camera\")" if self.detector
                   else None)
        if not why_not:
            try:
                from . import detector
                self.paper, self.paper_server = detector.start(
                    self.camera, self.cfg, self.dir / "paper_scene.jpg", section="paper", noun="paper")
            except SystemExit as e:    # OpenCV is missing
                why_not = " ".join(str(e).split())
            except OSError as e:       # its port is taken
                why_not = f"its page cannot use port {self.cfg['paper']['port']} ({e})"
        if why_not:
            self.paper_watch = False
            self.say("paper", f"paper.watch is on, but {why_not}; the flag goes up after printing instead", "error")

    def remote_servo(self, name: str):
        """A function that moves the servo called `name` on the other box."""
        def send(request: dict):
            body = json.dumps({"action": "servo", "name": name, "by": "other box", **request}).encode()
            try:
                urllib.request.urlopen(urllib.request.Request(
                    self.peer + "/api/action", data=body, method="POST",
                    headers={"X-Mailbox-Token": self.token, "Content-Type": "application/json"}), timeout=10).close()
            except urllib.error.HTTPError as e:  # pass on the other box's own explanation
                raise RuntimeError(json.load(e).get("error", f"HTTP {e.code}")) from None
        return send

    # ------------------------------------------------------------ recording

    def say(self, source: str, message: str, level: str = "info"):
        with self.state:
            self.events.append({"t": time.time(), "src": source, "level": level, "msg": message})
        log.log(logging.WARNING if level == "error" else logging.INFO, "%s: %s", source, message)

    def labels(self, flow: str) -> list:
        swap = CAMERA_STEPS if flow == "sender" and self.trigger == "camera" else {}
        return [(key, swap.get(key, label)) for key, label in STEPS[flow]]

    def begin(self, flow: str, letter_id: str | None = None):
        with self.state:
            self.runs[flow] = {"id": letter_id, "started": time.time(), "steps": [
                {"key": key, "label": label, "state": "pending", "at": None, "took": None, "note": ""}
                for key, label in self.labels(flow)]}

    def mark(self, flow: str, key: str, state: str, note: str = ""):
        """Move one step of the current run to active / done / failed / skipped."""
        with self.state:
            if self.runs[flow] is None:
                self.begin(flow)
            step = next(s for s in self.runs[flow]["steps"] if s["key"] == key)
            now = time.time()
            if state == "active":
                step["at"] = now
            elif step["at"]:
                step["took"] = now - step["at"]
            else:
                step["at"] = now
            step["state"], step["note"] = state, note or step["note"]

    def skip_rest(self, flow: str, after: str):
        keys = [k for k, _ in STEPS[flow]]
        for later in keys[keys.index(after) + 1:]:
            self.mark(flow, later, "skipped")

    def note_letter(self, letter_id: str, **fields):
        with self.state:
            record = next((r for r in self.letters if r["id"] == letter_id), None)
            if record is None:
                record = {"id": letter_id}
                self.letters.append(record)
            record.update(fields)

    # ---------------------------------------------------------- calibration

    def calibration_needed(self) -> list:
        """The calibration steps this box has, in order. The detectors' are done
        on their own pages and saved, so they carry over to the next start."""
        needed = ["empty_box"] if self.detector else ["camera_view"] if self.camera and self.sends else []
        return needed + (["empty_printer"] if self.paper else [])

    def calib_done(self) -> dict:
        return {"camera_view": self.calib["camera_view"],
                "empty_box": bool(self.detector and self.detector.is_calibrated()),
                "empty_printer": bool(self.paper and self.paper.is_calibrated())}

    @property
    def calibrated(self) -> bool:
        done = self.calib_done()
        return all(done[part] for part in self.calibration_needed())

    def calibration_step(self, part: str):
        self.calib[part] = True
        self.say("calibration", f"{CALIBRATION[part].lower()} done")
        if self.calibrated and not self.calibrated_at:
            self.calibrated_at = time.time()
            self.say("calibration", "all done: the box is live")
        self.light(self.rest_light())

    def learn_empty(self, paper: bool = False) -> str:
        """Save what the empty box (or the printer's exit with no paper) looks
        like, keeping the area selected on the detector's page."""
        det = self.paper if paper else self.detector
        if not det:
            raise ValueError("the paper watch is not running (paper.watch)" if paper
                             else "the letter detector is not running (box.trigger is not 'camera')")
        if not self.camera.streaming:
            raise ValueError("the camera is not streaming")
        try:
            done = det.calibrate(keep_roi=True)
        except RuntimeError as e:
            raise ValueError(str(e)) from None
        roi = done["roi"]
        return (f"learned the {'printer with no paper' if paper else 'empty box'}, "
                + (f"watching the selected area ({roi[2]} x {roi[3]} px)" if roi
                   else "watching the whole picture" if paper
                   else "watching the whole picture: select the slot on its page"))

    # -------------------------------------------------------------- sending

    def capture(self, seen: dict | None = None) -> tuple[Image.Image, bool]:
        """The photo for the letter, and whether it is already straightened to
        the card. With the detector it is flipped like the detector's page and
        straightened from the outline of the letter it saw (or cut to the
        selected area when it saw none)."""
        if self.camera:
            photo = self.camera.photo()   # the sharpest frame of the last second; instant
        else:
            with tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / "photo.jpg"
                command = self.cfg["camera"]["capture_command"].format(out=out)
                done = subprocess.run(shlex.split(command), capture_output=True, text=True, timeout=60)
                if done.returncode or not out.exists():
                    raise RuntimeError("camera command failed: " + (done.stderr.strip()[-200:] or f"exit {done.returncode}"))
                photo = Image.open(out)
                photo.load()
        why_not, straightened = letter.photo_problem(photo), False  # exposure is judged on the whole picture
        if self.detector and not why_not:
            photo, straightened = self.detector.letter_photo(photo.convert("RGB"), seen)
        photo.convert("RGB").save(self.dir / "raw.jpg", quality=90)
        if why_not:
            raise ValueError(why_not)
        return photo, straightened

    def letter_options(self, straightened: bool) -> dict:
        """How letter.py cleans up the photo. The detector's photo is already
        flipped, so letter.mirror does not apply; once it is straightened to
        the card there is nothing left to crop either."""
        if not self.detector:
            return self.cfg["letter"]
        return {**self.cfg["letter"], "mirror": False, "crop": "none" if straightened else "auto"}

    def cycle(self, send: bool = True, by: str = "dashboard", before: dict | None = None):
        """Photo -> clean-up -> send -> drop. With send=False it stops after the clean-up.

        `by` is what started it: "dashboard", "door" or "camera". The door and
        camera mark their own first steps. `before` is the run to show again if
        the camera's letter turns out not to be there; then it returns "gone".
        """
        if not self.working.acquire(blocking=False):
            raise Busy("the box is in the middle of a letter")
        key, seen = "closed", None
        lights = self.trigger != "camera"  # with the detector the light never changes during a letter
        try:
            if by == "dashboard":
                self.begin("sender")
                self.mark("sender", "door", "skipped", "started from the dashboard")
                self.mark("sender", key, "skipped")
                if lights:
                    self.light(True)
                    time.sleep(0.5 if self.led.kind != "sim" else 0)  # let the light reach the photo
                if self.detector:
                    seen = self.detector.letter_now()
            elif by == "door":
                self.mark("sender", key, "active")
                time.sleep(self.cfg["camera"]["settle"])
                self.mark("sender", key, "done")
            elif by == "camera":
                settle = self.cfg["camera"]["still"]
                self.mark("sender", key, "active", f"waiting {settle:g} s for it to settle")
                time.sleep(settle)
                self.mark("sender", key, "active", "waiting for the outline to hold still (the hand to leave)")
                seen, steady_for = self.wait_steady()
                if seen is None:
                    with self.state:
                        self.runs["sender"] = before
                    self.say("camera", f"something moved in the box, but after {settle:g} s nothing was left there")
                    return "gone"
                self.mark("sender", key, "done", f"held still for {steady_for:.1f} s")

            key = "capture"
            self.mark("sender", key, "active")
            photo, straightened = self.capture(seen)
            self.mark("sender", key, "done", f"{photo.width} x {photo.height}"
                      + (", straightened from the detector's outline" if straightened
                         else ", cut to the selected area" if self.detector else ""))

            key = "process"
            self.mark("sender", key, "active")
            options = self.letter_options(straightened)
            strip, preview = letter.process_pair(photo, options, self.cfg["printer"]["width"])
            strip.save(self.dir / "strip.png")
            preview.save(self.dir / "preview.png")
            why_not = letter.problem(strip, options)
            if why_not:
                raise ValueError(why_not)
            self.mark("sender", key, "done", f"prints 48 x {strip.height / 8:.0f} mm")
            if not send:
                self.mark("sender", "send", "skipped", "photo only")
                self.mark("sender", "drop", "skipped", "photo only")
                return

            key = "send"
            self.mark("sender", key, "active")
            letter_id = time.strftime("%Y%m%d-%H%M%S")
            with self.state:
                self.runs["sender"]["id"] = letter_id
            strip.save(self.outbox / f"{letter_id}.png")
            self.note_letter(letter_id, sent_at=time.time(), status="queued")
            waiting = self.flush_outbox()
            self.mark("sender", key, "done", "waiting in the outbox; the other box is unreachable"
                      if waiting else self.link["detail"])

            key = "drop"
            why_not = self.drop_blocked()
            if why_not:
                self.mark("sender", key, "skipped", why_not + "; the flap did not move")
                return
            self.mark("sender", key, "active")
            self.trapdoor.go("open")
            self.say("trapdoor", f"open ({self.trapdoor.where()})")
            time.sleep(self.cfg["trapdoor"]["hold"])
            self.trapdoor.go("closed")
            self.say("trapdoor", f"closed ({self.trapdoor.where()})")
            if self.trapdoor.fault:
                raise RuntimeError(self.trapdoor.fault)
            self.dispensed_at, self.dispense_count = time.monotonic(), self.dispense_count + 1
            self.mark("sender", key, "done")
        except Exception as e:
            self.mark("sender", key, "failed", str(e))
            self.skip_rest("sender", key)
            outcome = ("the letter was sent, but the trapdoor did not finish" if key == "drop"
                       else "nothing was sent and the card is still in the box")
            self.say("sender", f"stopped at '{key}': {e}. {outcome[0].upper() + outcome[1:]}.", "error")
            if lights:
                self.led.blink()
        finally:
            if lights:
                self.light(self.rest_light())
            self.working.release()

    def wait_steady(self) -> tuple[dict | None, float]:
        """The letter once its outline has stopped changing for camera.steady
        seconds. A hand still holding the card keeps moving, so the card and
        the hand together keep changing shape; once the hand is out, the card's
        outline stays put. Gives up after camera.steady_max seconds and returns
        the letter as it is then. Returns (None, 0) if nothing is left."""
        from .detector import _iou

        def fill(box: dict) -> float:
            """How much of its outline (the rotated rectangle around it) the change fills."""
            q = box.get("quad") or []
            rect = abs(sum(q[i][0] * q[i - 1][1] - q[i - 1][0] * q[i][1] for i in range(len(q)))) / 2
            return box["area"] / rect if rect else 0.0

        c = self.cfg["camera"]
        start = time.time()
        history: deque = deque()   # (time, box) of the last few seconds
        gone_since = None
        while True:
            now = time.time()
            seen = self.detector.letter_now()
            if seen is None:
                gone_since = gone_since or now
                if now - gone_since > 3:      # nothing there for 3 s: it was not a letter
                    return None, 0.0
                history.clear()
            else:
                gone_since = None
                history.append((now, seen))
                while history and now - history[0][0] > c["steady"] + 0.5:
                    history.popleft()
                span = now - history[0][0]
                card_like = fill(seen) >= c["card_fill"]
                if span >= c["steady"] and card_like and all(_iou(box, seen) >= 0.9 for _, box in history):
                    return seen, span
                if now - start > c["steady_max"]:
                    self.say("camera", f"after {c['steady_max']:g} s the letter was still "
                             + ("moving" if card_like else f"not card-shaped (fills {fill(seen):.0%} of its outline; "
                                "a hand still in?)") + "; taking the photo anyway")
                    return seen, 0.0
            time.sleep(0.1)

    def drop_blocked(self) -> str | None:
        """Why the trapdoor must not open by itself right now, if it must not."""
        if not self.cfg["trapdoor"]["auto"]:
            return "automatic drop is off (trapdoor.auto)"
        if self.trapdoor.kind in ("pca9685", "gpio") and self.trapdoor.angle is None:
            return "the trapdoor's position is unknown"
        return None

    def flush_outbox(self) -> int:
        """Post every waiting letter, oldest first. Returns how many are still waiting."""
        pending = sorted(self.outbox.glob("*.png"))
        for i, path in enumerate(pending):
            request = urllib.request.Request(
                self.peer + "/letter", data=path.read_bytes(), method="POST",
                headers={"Content-Type": "image/png", "X-Mailbox-Token": self.token, "X-Letter-Id": path.stem})
            started = time.time()
            try:
                if not self.peer:
                    raise OSError("box.peer_url is not set")
                urllib.request.urlopen(request, timeout=30).close()
            except OSError as e:  # includes HTTP errors and timeouts
                reason = (f"{e.code} {e.reason}" if isinstance(e, urllib.error.HTTPError)
                          else str(getattr(e, "reason", e)))
                self.link = {"ok": False, "at": time.time(), "detail": reason}
                self.say("link", f"could not deliver letter {path.stem}: {reason}", "error")
                return len(pending) - i
            ms = (time.time() - started) * 1000
            path.rename(self.outbox / "sent" / path.name)
            self.link = {"ok": True, "at": time.time(), "ms": ms, "detail": f"accepted in {ms:.0f} ms"}
            self.note_letter(path.stem, status="delivered", delivered_at=time.time(), ms=ms)
            self.say("link", f"letter {path.stem} delivered to {self.peer} in {ms:.0f} ms")
        return 0

    # ------------------------------------------------- the letter detector

    def set_watching(self, state: str, detail: str = ""):
        self.watching = {"state": state, "detail": detail}

    def watch_detector(self):
        """Send each new letter the detector confirms (auto_dispense.py, plus sending).

        The detector counts a new letter once, when it first stays put. After
        each letter the box waits detector.cooldown seconds, and anything seen
        until then counts as dealt with: the trapdoor's own movement, or a card
        that did not fall, is not sent again.
        """
        quiet_until = 0.0
        while True:
            time.sleep(0.1)
            seen, now = self.detector.letter_now(), time.time()
            why = ("no picture from the camera" if not self.camera.streaming
                   else "waiting for the empty box to be calibrated" if not self.detector.is_calibrated()
                   else "auto mode is off" if not self.armed
                   else "busy with a letter" if self.working.locked()
                   else "letting the box settle after the trapdoor" if now < quiet_until else None)
            if why:
                if now < quiet_until:
                    self.handled_event = self.detector.event_id
                self.set_watching(why, (self.camera.error or "") if not self.camera.streaming else "")
                continue
            if seen is None or self.detector.event_id == self.handled_event:
                self.set_watching("watching", "ready for a letter" if seen is None
                                  else "the last letter is still in the box; take it out to send another")
                continue
            self.handled_event = self.detector.event_id
            with self.state:
                before = self.runs["sender"]  # shown again if this turns out to be nothing
            self.begin("sender")
            self.mark("sender", "door", "done", f"{seen['width']} x {seen['height']} px at ({seen['cx']}, {seen['cy']})")
            self.say("camera", f"letter detected at ({seen['cx']}, {seen['cy']})")
            self.set_watching("letter seen", "photographing and sending it")
            try:
                if self.cycle(by="camera", before=before) == "gone":
                    continue  # nothing was left and nothing moved: watch again straight away
            except Busy:
                pass
            quiet_until = time.time() + self.cfg["detector"]["cooldown"]

    def dispense_status(self) -> dict:
        """For the detector page's No Letter / Letter Detected / Letter Dispensed card."""
        if self.dispensed_at is None:
            return {"dispense": {"state": "idle", "count": 0, "age_seconds": None}}
        age = time.monotonic() - self.dispensed_at
        return {"dispense": {"state": "dispensed" if age < DISPENSED_SHOW else "idle",
                             "count": self.dispense_count, "age_seconds": round(age, 1)}}

    def check_view(self, image: Image.Image):
        """What the dashboard's camera-angle step shows over the picture."""
        gray = image.convert("L")
        w, h = gray.size
        corners = letter.find_corners(gray)
        self.view_info = {"t": time.time(), "problem": letter.photo_problem(image),
                          "corners": [[round(x / w, 3), round(y / h, 3)] for x, y in corners] if corners else None}

    # ------------------------------------------------------------ receiving

    def accept(self, data: bytes, letter_id: str, sender: str):
        path = self.inbox / f"{letter_id}.png"
        path.write_bytes(data)
        self.begin("receiver", letter_id)
        self.mark("receiver", "received", "done", f"{len(data)} bytes from {sender}")
        self.note_letter(letter_id, status="received", received_at=time.time())
        self.say("link", f"letter {letter_id} received from {sender} ({len(data)} bytes)")
        self.print_jobs.put(path)

    def print_worker(self):
        while True:
            job = self.print_jobs.get()
            is_letter = isinstance(job, Path)
            image = Image.open(job) if is_letter else job
            if is_letter:
                image.save(self.dir / "strip.png")
                self.mark("receiver", "print", "active")
                if self.paper_watch and self.cfg["flag"]["auto"]:
                    self.mark("receiver", "flag", "active", "waiting for the print to come out of the printer")
            while True:
                try:
                    with Printer(self.cfg["printer"]) as printer:
                        if is_letter and self.paper_watch:
                            self.paper_printing()  # connected: only now can paper come out
                        printer.print_image(image)
                    self.printing = {"ok": True, "at": time.time(), "detail": "last print went through"}
                    break
                except (PrinterError, OSError) as e:
                    self.printing = {"ok": False, "at": time.time(), "detail": str(e)}
                    self.say("printer", f"{e}; trying again in {PRINT_RETRY} s", "error")
                    if is_letter:
                        self.mark("receiver", "print", "active", f"printer unreachable, retrying: {e}")
                    time.sleep(PRINT_RETRY)
            self.say("printer", f"printed {job.stem if is_letter else 'a test page'} (48 x {image.height / 8:.0f} mm)")
            if is_letter:
                job.rename(self.inbox / "printed" / job.name)
                self.mark("receiver", "print", "done", f"48 x {image.height / 8:.0f} mm")
                self.note_letter(job.stem, status="printed", printed_at=time.time())
                if self.paper_watch:
                    with self.flag_lock:
                        self.waiting, self.print_active, self.printed_at = True, False, time.time()
                    if not self.cfg["flag"]["auto"]:
                        self.mark("receiver", "flag", "skipped", "automatic flag is off (flag.auto); the flag did not move")
                    continue
                self.waiting = True
                if not self.cfg["flag"]["auto"]:
                    self.mark("receiver", "flag", "skipped", "automatic flag is off (flag.auto); the flag did not move")
                else:
                    fault = self.raise_flag(True)
                    self.mark("receiver", "flag", "failed" if fault else "done", fault or self.flag.where())

    def raise_flag(self, up: bool) -> str | None:
        """Move the flag; returns what went wrong, if anything."""
        self.flag.go("up" if up else "down")
        self.flag_up = up
        if self.flag.fault:
            self.say("flag", f"could not move it {'up' if up else 'down'}: {self.flag.fault}", "error")
        else:
            self.say("flag", f"{'up' if up else 'down'} ({self.flag.where()})")
        return self.flag.fault

    def collect(self, how: str) -> str:
        """The printed letter has been taken: lower the flag."""
        with self.flag_lock:
            if not self.waiting:
                return "no printed letter was waiting"
            self.waiting, self.paper_seen = False, False
            fault = self.raise_flag(False) if self.cfg["flag"]["auto"] and self.flag_up else None
        self.mark("receiver", "collected", "done", f"{how}; " + (f"flag down failed: {fault}" if fault
                  else "flag down" if self.cfg["flag"]["auto"] else "flag left alone (flag.auto is off)"))
        with self.state:
            for record in self.letters:
                if record.get("status") == "printed":
                    record.update(status="collected", collected_at=time.time())
        return "letter collected" + ("" if fault else ", flag down")

    # ------------------------------------------------------ the paper watch

    def watch_paper(self):
        """paper.watch: the flag goes up as soon as the camera sees the letter's
        print coming out of the printer, and down once the print has been gone
        for paper.gone seconds after printing: it was taken.

        The camera does not read the print, it only measures how much of the
        selected area differs from the printer with no paper, whatever shape
        the paper curls into. Paper, or the hand taking it, keeps the flag up.
        The print counts as gone once less than paper.taken_below of the most
        seen is left: tearing leaves an edge behind. If the camera never sees
        the print (no picture, not calibrated, or aimed elsewhere), the flag
        goes up after printing anyway, and comes down with the dashboard's button.
        """
        p = self.cfg["paper"]
        last_seen = 0.0
        while True:
            time.sleep(0.1)
            now = time.time()
            blind = ("has no picture" if not self.camera.streaming
                     else "is not calibrated" if not self.paper.is_calibrated() else None)
            seen = anything = None
            if not blind:
                seen, anything = self.paper.letter_now(), self.paper.anything_now()
            area = self.paper_area = anything["area"] if anything else 0
            with self.flag_lock:
                expecting = self.print_active or self.waiting
                if expecting:
                    self.paper_peak = max(self.paper_peak, area)
                if area and area >= p["taken_below"] * self.paper_peak:
                    last_seen = now
                # more than was already there when it started printing (an old torn edge, say)
                if seen and expecting and not self.paper_seen and seen["area"] > 2 * self.paper_base:
                    self.paper_seen = True
                    self.say("paper", "the print is at the printer's exit")
                if expecting and not self.flag_handled and self.paper_seen:
                    self.flag_for_letter("the print came out of the printer")
                elif self.waiting and not self.flag_handled and blind:
                    self.flag_for_letter(f"raised after printing: the paper camera {blind}")
                elif self.waiting and not self.flag_handled and now - self.printed_at >= p["wait"]:
                    self.flag_for_letter(f"raised after printing: the camera did not see the print "
                                         f"within {p['wait']:g} s; lower it with the dashboard button")
                    self.say("paper", f"no print seen at the printer's exit {p['wait']:g} s after printing; "
                             "check the selected area on the paper page", "error")
                elif (self.waiting and not self.print_active and self.paper_seen and not blind
                      and now - last_seen >= p["gone"]):
                    self.say("paper", "the print was taken out of the printer: " + self.collect("taken out of the printer"))
                    if p["relearn"]:
                        self.relearn_printer(area)
                self.set_paper(blind, seen, anything)

    def relearn_printer(self, left: int):
        """Learn the printer again just after a print was taken, so the edge the
        tear left behind does not count as paper next time."""
        try:
            self.paper.calibrate(keep_roi=True)
        except RuntimeError as e:
            self.say("paper", f"could not learn the printer again: {e}", "error")
            return
        self.paper_area = self.paper_base = self.paper_peak = 0
        self.say("paper", "learned the printer again with the print gone"
                 + (f" ({left} px of torn edge left behind)" if left else ""))

    def paper_printing(self):
        """The printer is connected and the letter's paper is about to move."""
        with self.flag_lock:
            self.print_active = True
            if not (self.waiting and self.paper_seen):  # else the last print still hangs there
                self.paper_seen, self.paper_base, self.paper_peak = False, self.paper_area, 0
            self.flag_handled = not self.cfg["flag"]["auto"]

    def flag_for_letter(self, note: str):
        self.flag_handled = True
        fault = self.raise_flag(True)
        self.mark("receiver", "flag", "failed" if fault else "done", fault or note)

    def set_paper(self, blind: str | None, seen, anything):
        """What the dashboard shows for the paper watch."""
        if blind:
            state = {"has no picture": "no picture", "is not calibrated": "not calibrated"}.get(blind, "no area selected")
            detail = (self.camera.error or "" if not self.camera.streaming
                      else "tear off the paper, then press \"Learn the printer with no paper\" on the dashboard")
        else:
            state = ("paper at the printer" if seen else "something at the printer" if anything else "no paper")
            if anything:
                state += f" ({anything['area']} px)"
            detail = ("printing: waiting for the print to come out" if self.print_active and not self.paper_seen
                      else f"the flag comes down {self.cfg['paper']['gone']:g} s after the print is taken out"
                      if self.waiting and self.paper_seen else "")
        self.paper_state = {"state": state, "detail": detail}

    # ------------------------------------------------------------- the door

    def light(self, on: bool):
        if self.led.on != on:
            self.led.set(on)
            self.say("light", "on" if on else "off")

    def rest_light(self) -> bool:
        """Whether the light stays on between letters."""
        if self.trigger == "camera":  # constant: any change would look like a letter to the detector
            return self.cfg["camera"]["watch_light"]
        return self.door_open

    def door_changed(self, is_open: bool):
        self.say("door", "opened" if is_open else "closed")
        if not self.armed:
            return
        if is_open and self.receives and self.waiting:
            self.collect("door opened")
        if not self.sends or self.trigger != "door":
            self.light(self.rest_light())
            return
        if not self.calibrated:
            self.say("door", "the box is not calibrated yet, so the door does not start a letter", "error")
            return
        if is_open:
            self.light(True)
            if not self.working.locked():
                self.begin("sender")
                self.mark("sender", "door", "done", "light on")
        else:
            threading.Thread(target=self.cycle_from_door, daemon=True).start()

    def cycle_from_door(self):
        try:
            self.cycle(by="door")
        except Busy as e:
            self.say("sender", str(e), "error")

    def watch(self):
        """Poll the door ten times a second; also retry the outbox and check the link."""
        changed_for, last_retry, last_check = 0, 0.0, 0.0
        while True:
            time.sleep(0.1)
            if self.door.is_open() != self.door_open:
                changed_for += 1
                if changed_for >= 3:  # steady for 0.3 s, not a flicker
                    self.door_open, changed_for = not self.door_open, 0
                    self.door_changed(self.door_open)
            else:
                changed_for = 0
            now = time.time()
            if self.sends and now - last_retry > OUTBOX_RETRY and not self.working.locked():
                last_retry = now
                if any(self.outbox.glob("*.png")):
                    self.flush_outbox()
            if self.peer and now - last_check > LINK_CHECK:
                last_check = now
                threading.Thread(target=self.check_link, daemon=True).start()

    def check_link(self):
        started = time.time()
        try:
            urllib.request.urlopen(self.peer + "/health", timeout=5).close()
            ms = (time.time() - started) * 1000
            link = {"ok": True, "at": time.time(), "ms": ms, "detail": f"answers in {ms:.0f} ms"}
        except OSError as e:
            link = {"ok": False, "at": time.time(), "detail": str(getattr(e, "reason", e))}
        if link["ok"] != self.link.get("ok"):
            self.say("link", f"the other box {'is reachable' if link['ok'] else 'is not reachable: ' + link['detail']}",
                     "info" if link["ok"] else "error")
        self.link = link

    # ------------------------------------------------- dashboard: read side

    def status(self) -> dict:
        mtime = lambda name: (self.dir / name).stat().st_mtime if (self.dir / name).exists() else None
        L, det = self.cfg["letter"], self.detector
        with self.state:
            return {
                "name": self.name, "sends": self.sends, "receives": self.receives, "armed": self.armed,
                "time": time.time(), "busy": self.working.locked(), "peer_url": self.peer, "trigger": self.trigger,
                "calibration": {"needed": self.calibration_needed(), "done": self.calib_done(),
                                "calibrated": self.calibrated,
                                "at": det.calibrated_at if det else self.paper.calibrated_at if self.paper
                                else self.calibrated_at},
                "watching": self.watching if det else None,
                "detector": {"port": self.cfg["detector"]["port"], "calibrated": det.is_calibrated(),
                             "roi": det.stats()["roi"], "flips": dict(det.flips),
                             "event": det.event_id} if det else None,
                "paper": {"port": self.cfg["paper"]["port"], "calibrated": self.paper.is_calibrated(),
                          "roi": self.paper.stats()["roi"], "gone": self.cfg["paper"]["gone"],
                          **self.paper_state} if self.paper else None,
                "door": {"open": self.door_open, **self.door.status()},
                "light": self.led.status(),
                "trapdoor": {"auto": self.cfg["trapdoor"]["auto"], **self.trapdoor.status()},
                "flag": {"up": self.flag_up, "auto": self.cfg["flag"]["auto"], **self.flag.status()},
                "waiting": self.waiting,
                "found": hardware.found(),
                "camera": {"present": bool(self.camera), "live_available": bool(self.camera),
                           "streaming": bool(self.camera and self.camera.streaming),
                           "error": self.camera.error if self.camera else None,
                           "locked": self.camera.locked if self.camera else None,
                           "mirror": L["mirror"] and not det, "rotate": L["rotate"], "crop": L["crop"],
                           "view": self.view_info},
                "printer": {"transport": self.cfg["printer"]["transport"], **self.printing},
                "link": self.link,
                "runs": json.loads(json.dumps(self.runs)),
                "step_labels": {flow: [label for _, label in self.labels(flow)] for flow in STEPS},
                "letters": list(self.letters), "events": list(self.events)[-200:],
                "images": {name: mtime(file) for name, file in IMAGES.items()},
                "outbox": len(list(self.outbox.glob("*.png"))), "inbox": len(list(self.inbox.glob("*.png"))),
            }

    # ------------------------------------------------ dashboard: write side

    def act(self, request: dict) -> str:
        """Run one manual action from the dashboard. Returns a line for the event log."""
        action = request.get("action")
        if action in ("door_open", "door_close"):
            if self.door.kind != "sim":
                raise ValueError("the door has a real sensor; move the real door")
            self.door.sim_open = action == "door_open"
            return f"simulated door {'opened' if self.door.sim_open else 'closed'}"
        if action == "collected":
            if not self.receives:
                raise ValueError("this box does not receive letters")
            return self.collect("marked collected on the dashboard")
        if action == "arm":
            self.armed = bool(request.get("on"))
            return f"auto mode {'on' if self.armed else 'off'}"
        if action == "light":
            self.light(bool(request.get("on")))
            return "light switched by hand"
        if action == "servo":
            name = request["name"]
            servo = {"trapdoor": self.trapdoor, "flag": self.flag}[name]
            if request.get("by") == "other box" and servo.kind == "remote":
                raise ValueError(f"both boxes have the {name} set to remote; "
                                 "give it a real driver on the box it is wired to")
            if "step" in request:  # nudge by a few degrees from where it is
                if servo.angle is None:
                    raise ValueError(f"move the {name} to an angle first, so a step has somewhere to start")
                servo.move(servo.angle + float(request["step"]))
            elif "angle" in request:
                servo.move(request["angle"])
            else:
                servo.go(request["to"])
            if servo is self.flag:
                self.flag_up = servo.at == "up"
            if servo.fault:
                raise ValueError(f"{name}: {servo.fault}")
            if servo.at:
                return f"{name} moved to {servo.at} ({servo.where()})"
            return f"{name} moved to {servo.where()}"
        if action == "servo_port":
            name = request["name"]
            servo, other = ((self.trapdoor, self.flag) if name == "trapdoor" else (self.flag, self.trapdoor))
            if servo.kind != "pca9685":
                raise ValueError(f"the {name} is not on this box's servo board (driver {servo.kind!r})")
            channel = int(request["channel"])
            if not 0 <= channel <= 15:
                raise ValueError("the servo board has ports 0 to 15")
            if other.kind == "pca9685" and other.channel == channel:
                raise ValueError(f"port {channel} is the {'flag' if name == 'trapdoor' else 'trapdoor'}'s")
            old = servo.channel
            servo.use_channel(channel)
            config.save_setting(self.config_path, name, "channel", channel)
            self.cfg[name]["channel"] = channel
            if servo is self.flag:
                self.flag_up = False
            return f"{name} moved from port {old} to port {channel} (saved in {self.config_path}); move it to check"
        if action == "save_position":
            name, position = request["name"], request["position"]
            servo = {"trapdoor": self.trapdoor, "flag": self.flag}[name]
            if position not in servo.positions:
                raise ValueError(f"the {name} has no position called {position!r}")
            if servo.kind == "remote":
                raise ValueError(f"the {name} is wired to the other box; set its angles on that box's dashboard")
            if servo.angle is None:
                raise ValueError(f"move the {name} first, then save where it is")
            angle = round(servo.angle)
            config.save_setting(self.config_path, name, f"{position}_angle", angle)
            self.cfg[name][f"{position}_angle"] = servo.positions[position] = angle
            servo.at = position
            return f"{name}: {position} is now {angle} deg (saved in {self.config_path})"
        if action == "confirm":
            if request.get("part") != "camera_view":
                raise ValueError(f"unknown calibration step {request.get('part')!r}")
            if not self.camera or not self.camera.streaming:
                raise ValueError("the camera is not streaming")
            self.calibration_step("camera_view")
            return "camera angle confirmed"
        if action == "learn_empty":
            return self.learn_empty()
        if action == "learn_paper":
            return self.learn_empty(paper=True)
        if action == "recalibrate":
            self.calib = {"camera_view": False}
            self.calibrated_at = None
            done = []
            if self.detector:
                self.detector.forget()
                done.append("the empty box was forgotten; nothing happens by itself until it is learned again")
            if self.paper:
                self.paper.forget()
                done.append("the printer's paper exit was forgotten; until it is learned again, "
                            "the flag goes up after printing")
            if done:
                return ". ".join(done)
            self.light(self.rest_light())
            return "calibration started again; nothing happens by itself until it is done"
        if action == "view":
            return self.set_view(request)
        if action in ("photo", "send_now"):
            if not self.sends:
                raise ValueError("this box does not send")
            if self.working.locked():
                raise Busy("the box is in the middle of a letter")
            threading.Thread(target=self.cycle, kwargs={"send": action == "send_now"}, daemon=True).start()
            return "photo and clean-up started" if action == "photo" else "photo and send started"
        if action == "retry_outbox":
            return f"{self.flush_outbox()} letters still waiting"
        if action == "test_print":
            self.print_jobs.put(test_page(self.cfg["printer"]["width"]))
            return "test page queued"
        if action == "reprint":
            printed = sorted((self.inbox / "printed").glob("*.png"))
            if not printed:
                raise ValueError("no letter has been printed yet")
            self.print_jobs.put(Image.open(printed[-1]))
            return f"letter {printed[-1].stem} queued again"
        raise ValueError(f"unknown action {action!r}")

    def set_view(self, request: dict) -> str:
        """Turn, mirror or crop the camera picture, and save it in mailbox.toml."""
        L = self.cfg["letter"]
        if "rotate_by" in request:
            key, value = "rotate", (L["rotate"] + int(request["rotate_by"])) % 360
        elif "mirror" in request:
            key, value = "mirror", bool(request["mirror"])
        elif "crop" in request:
            key, value = "crop", request["crop"]
            if value != "auto":
                value = [round(min(max(float(v), 0.0), 1.0), 3) for v in value]
                if len(value) != 4 or value[2] - value[0] < 0.05 or value[3] - value[1] < 0.05:
                    raise ValueError("draw a bigger box around the card")
        else:
            raise ValueError("nothing to change")
        config.save_setting(self.config_path, "letter", key, value)
        L[key] = value
        note = ""
        if key in ("rotate", "mirror") and L["crop"] != "auto":  # a box drawn on the old picture no longer fits
            config.save_setting(self.config_path, "letter", "crop", "auto")
            L["crop"], note = "auto", "; the marked card area was cleared, mark it again"
        return f"camera picture: {key} is now {value}{note}"


# The pictures the dashboard shows, by the name it asks for
IMAGES = {"raw": "raw.jpg", "preview": "preview.png", "strip": "strip.png", "empty": "null_scene.jpg",
          "paper": "paper_scene.jpg"}

LIVE_PAGE = """<!doctype html><meta charset="utf-8"><title>Mailbox camera</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<body style="margin:0;background:#14213d;color:#eef1f6;font:15px/1.45 'Avenir Next',Avenir,system-ui,sans-serif;text-align:center">
<p style="margin:10px 16px">Live view of the mailbox camera{note}. Fit the whole card in view with darker
background on all four sides.</p>
<img id="cam" alt="Live camera" style="max-width:100%;max-height:88vh;transform:{flip}">
<p id="msg" style="margin:10px 16px;color:#ffb3bb"></p>
<script>
const token = new URLSearchParams(location.search).get("token") || localStorage.getItem("mailbox-token") || "";
const cam = document.getElementById("cam");
cam.onerror = () => document.getElementById("msg").textContent =
  "No picture. The token may be wrong, or the camera is not streaming.";
cam.src = "/api/live?token=" + encodeURIComponent(token);
</script>
"""


class Handler(BaseHTTPRequestHandler):
    def reply(self, code: int, body: bytes | str | dict, kind: str = "text/plain"):
        if isinstance(body, dict):
            body, kind = json.dumps(body), "application/json"
        body = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.cors()
        self.end_headers()
        self.wfile.write(body)

    def cors(self):  # the dashboard page from one box reads the other box too
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Mailbox-Token")
        self.send_header("Cache-Control", "no-store")

    def allowed(self) -> bool:
        given = self.headers.get("X-Mailbox-Token") or parse_qs(urlparse(self.path).query).get("token", [""])[0]
        if hmac.compare_digest(given.encode(), self.server.box.token.encode()):
            return True
        self.reply(403, {"error": "wrong or missing token"})
        return False

    def body(self) -> bytes | None:
        length = int(self.headers.get("Content-Length") or 0)
        if not 0 < length <= MAX_BYTES:
            self.reply(413, {"error": "empty or too large"})
            return None
        return self.rfile.read(length)

    def do_OPTIONS(self):
        self.send_response(204)
        self.cors()
        self.end_headers()

    def do_GET(self):
        box, path = self.server.box, urlparse(self.path).path
        if path == "/":
            return self.reply(200, (Path(__file__).parent / "dashboard.html").read_bytes(), "text/html")
        if path == "/health":
            return self.reply(200, "ok\n")
        if path == "/live":
            mirror = box.cfg["letter"]["mirror"] and not box.detector
            page = LIVE_PAGE.replace("{note}", " (un-mirrored, as the letter will be read)" if mirror else "")
            return self.reply(200, page.replace("{flip}", "scaleX(-1)" if mirror else "none"), "text/html")
        if not self.allowed():
            return
        if path == "/api/status":
            return self.reply(200, box.status())
        if path.startswith("/api/image/"):
            file = IMAGES.get(path.rsplit("/", 1)[1])
            if not file or not (box.dir / file).exists():
                return self.reply(404, {"error": "no such picture yet"})
            return self.reply(200, (box.dir / file).read_bytes(), "image/jpeg" if file.endswith("jpg") else "image/png")
        if path == "/api/view":
            got = box.camera and box.camera.view(box.cfg["letter"]["mirror"], box.cfg["letter"]["rotate"])
            if not got:
                return self.reply(409, {"error": "no picture from the camera yet"})
            box.check_view(got[0])
            return self.reply(200, got[1], "image/jpeg")
        if path == "/api/live":
            return self.live()
        self.reply(404, {"error": "not found"})

    def live(self):
        box = self.server.box
        if not box.camera:
            return self.reply(409, {"error": "this box has no camera"})
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace;boundary=frame")
        self.cors()
        self.end_headers()
        seen = 0
        try:
            while True:
                seen, jpeg = box.camera.wait_new(seen, 3)
                if jpeg:
                    self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n"
                                     % len(jpeg) + jpeg + b"\r\n")
                time.sleep(0.2)  # about five frames a second is plenty to aim by
        except (BrokenPipeError, ConnectionResetError):
            pass  # the viewer closed the page

    def do_POST(self):
        box, path = self.server.box, urlparse(self.path).path
        if not self.allowed():
            return
        data = self.body()
        if data is None:
            return
        if path == "/letter":
            if not box.receives:
                return self.reply(409, {"error": "this box does not receive letters"})
            try:
                Image.open(io.BytesIO(data)).verify()
            except Exception:
                return self.reply(400, {"error": "not an image"})
            given = self.headers.get("X-Letter-Id", "")
            letter_id = given if given.replace("-", "").isalnum() and len(given) <= 40 else time.strftime("%Y%m%d-%H%M%S")
            box.accept(data, letter_id, self.client_address[0])
            return self.reply(202, {"queued": letter_id})
        if path == "/api/action":
            try:
                request = json.loads(data)
                source = "other box" if request.get("by") == "other box" else "dashboard"
                result = box.act(request)
            except Busy as e:
                return self.reply(409, {"error": str(e)})
            except (ValueError, KeyError, TypeError) as e:
                return self.reply(400, {"error": str(e)})
            box.say(source, result)
            return self.reply(200, {"ok": result})
        self.reply(404, {"error": "not found"})

    def log_message(self, fmt, *args):
        pass


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--config")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    cfg = config.load(args.config)
    config_path = config.path_of(args.config)
    if not cfg["box"]["token"]:
        raise SystemExit("set box.token in mailbox.toml; without it anyone on the network "
                         "could see letters, print, and move the servos")
    box = Box(cfg, config_path)
    for waiting in sorted(box.inbox.glob("*.png")):  # letters that arrived but never printed
        box.begin("receiver", waiting.stem)
        box.mark("receiver", "received", "done", "found waiting at start-up")
        box.print_jobs.put(waiting)
    threading.Thread(target=box.print_worker, daemon=True).start()
    threading.Thread(target=box.watch, daemon=True).start()
    if box.detector:
        threading.Thread(target=box.detector_server.serve_forever, daemon=True).start()
        threading.Thread(target=box.watch_detector, daemon=True).start()
        box.say("camera", f"letter detector page on port {cfg['detector']['port']}"
                + ("" if box.detector.is_calibrated() else ": calibrate the empty box there first"))
    if box.paper:
        threading.Thread(target=box.paper_server.serve_forever, daemon=True).start()
        threading.Thread(target=box.watch_paper, daemon=True).start()
        box.say("paper", f"paper camera page on port {cfg['paper']['port']}"
                + ("" if box.paper.is_calibrated() else ": calibrate it there with the paper torn off"))
    server = ThreadingHTTPServer(("0.0.0.0", cfg["box"]["port"]), Handler)
    server.box = box
    box.say("box", f"{box.name} started on port {cfg['box']['port']}")
    server.serve_forever()


if __name__ == "__main__":
    main()
