"""
Fridge Watch: a Pi with a webcam that keeps track of what each roommate put
in the shared fridge and warns them before it goes off.

The whole interaction happens in front of the webcam:

  1. Hold a food item up to the camera. YOLO names it (banana, apple, bottle...).
  2. Put it down and hold up fingers to say whose it is:
       1-4 fingers -> roommate 1-4 claims it
       open palm (5) -> it's been used up; remove the oldest one of that kind
  3. Every item gets a shelf life by type. When one has a day or less left,
     an alert goes to IDD/fridgewatch/alert on the class MQTT broker, and
     fridge_board.py on a laptop shows it (with a desktop notification).

The finger count is the most fingers on any visible hand, so the hand still
holding the item (curled around it) doesn't get counted as a claim.

Run on the Pi (Lab 5's venv has YOLO, MediaPipe and paho-mqtt):
    ~/Interactive-Lab-Hub/Lab\\ 5/.venv/bin/python fridge_watch.py --names Aryan,Sam,Jo --day-seconds 30 --show

--day-seconds makes a "day" pass in that many real seconds, so an alert can
fire during a demo. --fake skips the camera and reads typed events instead:
"item banana", "fingers 2", "palm", "list".
"""
import argparse
import json
import os
import socket
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_MODEL = HERE.parent / "Lab 5" / "yolo26n_ncnn_model"
STORE = HERE / "items.json"

BROKER, PORT = "farlab.infosci.cornell.edu", 1883
USERNAME, PASSWORD = "idd", "device@theFarm"
ROOT = "IDD/fridgewatch"
ALERT = f"{ROOT}/alert"            # {"owner", "item", "days_left", "msg", "t"}
INVENTORY = f"{ROOT}/inventory"    # retained: the whole fridge, so a late board catches up
EVENT = f"{ROOT}/event"            # {"msg"}: added / removed / heard nothing, for the board's log

# Shelf life in days for the COCO classes YOLO knows that end up in a fridge.
# Rough fridge guidance, not food-safety advice; bottle stands in for milk/juice,
# cup and bowl for leftovers.
SHELF_LIFE = {
    "banana": 5, "apple": 14, "orange": 14, "broccoli": 5, "carrot": 21,
    "sandwich": 3, "hot dog": 4, "pizza": 4, "donut": 3, "cake": 4,
    "bottle": 7, "cup": 3, "bowl": 3, "wine glass": 3,
}

HOLD_FRAMES = 6        # item must be seen this many frames in a row before it counts
FINGER_FRAMES = 8      # finger count must hold steady this long
CLAIM_TIMEOUT = 10.0   # seconds to show fingers after the item is recognized
WARN_DAYS = 1.0        # alert when this many days or fewer are left


# ---------------------------------------------------------------- the fridge

class Fridge:
    def __init__(self, names, day_seconds, publish):
        self.names = names
        self.day_seconds = day_seconds
        self.publish = publish
        self.items = json.loads(STORE.read_text()) if STORE.exists() else []

    def save(self):
        STORE.write_text(json.dumps(self.items, indent=1))
        self.publish(INVENTORY, self.snapshot(), retain=True)

    def days_left(self, it):
        elapsed = (time.time() - it["added"]) / self.day_seconds
        return SHELF_LIFE.get(it["item"], 5) - elapsed

    def snapshot(self):
        rows = sorted(self.items, key=self.days_left)
        return {"t": now(), "items": [
            {"item": it["item"], "owner": it["owner"], "days_left": round(self.days_left(it), 1)}
            for it in rows]}

    def add(self, item, finger_count):
        owner = self.names[finger_count - 1]
        self.items.append({"item": item, "owner": owner, "added": time.time(), "warned": False, "expired": False})
        self.save()
        days = SHELF_LIFE.get(item, 5)
        self.event(f"{owner} added {item} (good for ~{days} days)")

    def remove(self, item):
        mine = [it for it in self.items if it["item"] == item]
        if not mine:
            self.event(f"no {item} in the fridge to remove")
            return
        oldest = min(mine, key=lambda it: it["added"])
        self.items.remove(oldest)
        self.save()
        self.event(f"{oldest['owner']}'s {item} used up, removed")

    def check(self):
        """Send each item's warning once, and its expired notice once."""
        changed = False
        for it in self.items:
            left = self.days_left(it)
            if left <= 0 and not it["expired"]:
                it["expired"] = it["warned"] = True
                self.alert(it, left, f"{it['owner']}, your {it['item']} has probably gone off. Check it or toss it.")
                changed = True
            elif left <= WARN_DAYS and not it["warned"]:
                it["warned"] = True
                self.alert(it, left, f"{it['owner']}, your {it['item']} expires within a day. Eat it soon!")
                changed = True
        if changed:
            self.save()

    def alert(self, it, left, msg):
        print(f"[ALERT] {msg}")
        self.last_alert = msg
        self.publish(ALERT, {"owner": it["owner"], "item": it["item"], "days_left": round(left, 1), "msg": msg, "t": now()})

    def event(self, msg):
        print(f"[fridge] {msg}")
        self.publish(EVENT, {"msg": msg, "t": now()})

    def show_list(self):
        for row in self.snapshot()["items"]:
            print(f"  {row['days_left']:5.1f} days  {row['owner']:<10} {row['item']}")
        if not self.items:
            print("  (empty)")


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


# ---------------------------------------------------------------- MQTT

def connect_mqtt():
    import paho.mqtt.client as mqtt
    client = mqtt.Client(client_id=f"fridgewatch-{socket.gethostname()}-{os.getpid()}", clean_session=True)
    client.username_pw_set(USERNAME, PASSWORD)
    client.will_set(f"{ROOT}/online", "0", retain=True)
    client.on_connect = lambda c, u, f, rc: (c.publish(f"{ROOT}/online", "1", retain=True),
                                             print(f"connected to {BROKER}" if rc == 0 else f"broker refused (rc={rc})"))
    try:
        client.connect(BROKER, PORT, keepalive=30)
        client.loop_start()
    except OSError as e:
        print(f"no broker ({e}); alerts will only print here")
        return lambda *a, **k: None

    def publish(topic, payload, retain=False):
        client.publish(topic, json.dumps(payload), retain=retain)
    return publish


# ---------------------------------------------------------------- vision

def count_fingers(hand):
    """Extended fingers on one MediaPipe hand. Uses distances from the wrist so it works at any rotation."""
    p = hand.landmark
    d = lambda a, b: ((p[a].x - p[b].x) ** 2 + (p[a].y - p[b].y) ** 2) ** 0.5
    n = sum(d(tip, 0) > d(pip, 0) * 1.1 for tip, pip in ((8, 6), (12, 10), (16, 14), (20, 18)))
    if d(4, 17) > d(3, 17) * 1.1 and d(4, 5) > d(3, 5):   # thumb tip away from the palm
        n += 1
    return n


class Eyes:
    """Webcam + YOLO for items + MediaPipe for fingers."""

    def __init__(self, model_path, show, conf, web=0):
        import cv2
        import mediapipe as mp
        from ultralytics import YOLO
        self.cv2 = cv2
        self.yolo = YOLO(str(model_path), task="detect")
        self.hands = mp.solutions.hands.Hands(max_num_hands=2, min_detection_confidence=0.6)
        self.draw = mp.solutions.drawing_utils
        self.mp_hands = mp.solutions.hands
        self.cap = cv2.VideoCapture(0)
        self.cap.set(3, 640)
        self.cap.set(4, 480)
        self.show = show
        self.conf = conf
        self.annotate = show or web       # draw boxes / hands / status on the frame
        self.jpeg = None
        if web:
            self.start_web(web)
        self.frame = None

    def grab(self):
        ok, self.frame = self.cap.read()
        if not ok:
            raise SystemExit("webcam read failed")

    def food(self):
        """Most confident fridge item in view, or None."""
        r = self.yolo(self.frame, imgsz=320, conf=self.conf, verbose=False)[0]
        best = None
        for box in r.boxes:
            name = r.names[int(box.cls)]
            c = float(box.conf)
            if name in SHELF_LIFE and (best is None or c > best[1]):
                best = (name, c, [int(v) for v in box.xyxy[0]])
        if best and self.annotate:
            x1, y1, x2, y2 = best[2]
            self.cv2.rectangle(self.frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
        return best[0] if best else None

    def fingers(self):
        """Most fingers on any visible hand, or None if no hand."""
        rgb = self.cv2.cvtColor(self.frame, self.cv2.COLOR_BGR2RGB)
        res = self.hands.process(rgb)
        if not res.multi_hand_landmarks:
            return None
        if self.annotate:
            for h in res.multi_hand_landmarks:
                self.draw.draw_landmarks(self.frame, h, self.mp_hands.HAND_CONNECTIONS)
        return max(count_fingers(h) for h in res.multi_hand_landmarks)

    def render(self, text):
        if not self.show and text != getattr(self, "_last_text", None):
            print(f"  [{time.strftime('%H:%M:%S')}] {text}")
            self._last_text = text
        if not self.annotate:
            return
        self.cv2.rectangle(self.frame, (0, 0), (640, 44), (0, 0, 0), -1)
        self.cv2.putText(self.frame, text, (10, 30), self.cv2.FONT_HERSHEY_SIMPLEX, 0.85, (255, 255, 255), 2)
        if self.jpeg is not None or hasattr(self, "server"):
            self.jpeg = self.cv2.imencode(".jpg", self.frame, [self.cv2.IMWRITE_JPEG_QUALITY, 75])[1].tobytes()
        if not self.show:
            return
        self.cv2.imshow("Fridge Watch", self.frame)
        if self.cv2.waitKey(1) & 0xFF == ord("q"):
            raise KeyboardInterrupt


    def start_web(self, port):
        """Serve the annotated camera feed as MJPEG at http://<pi>:<port>/ for any browser."""
        import threading
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        eyes = self
        run_id = str(os.getpid()).encode()

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                if self.path == "/id":
                    self.send_response(200)
                    self.send_header("Content-Type", "text/plain")
                    self.end_headers()
                    self.wfile.write(run_id)
                    return
                if not self.path.startswith("/stream"):
                    # The page reloads itself when a new run of this script takes over
                    # (e.g. preview -> real run), or when the stream drops, so nobody has to hit refresh.
                    page = (b"<html><head><title>Fridge Watch camera</title></head>"
                            b"<body style='margin:0;background:#000'>"
                            b"<img src='/stream' onerror='setTimeout(()=>location.reload(),1000)' "
                            b"style='width:100vw;height:100vh;object-fit:contain'>"
                            b"<script>const me='" + run_id + b"';"
                            b"setInterval(()=>fetch('/id',{cache:'no-store'}).then(r=>r.text())"
                            b".then(t=>{if(t!==me)location.reload()}).catch(()=>{}),1000);</script>"
                            b"</body></html>")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html")
                    self.end_headers()
                    self.wfile.write(page)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                self.end_headers()
                last = None
                try:
                    while True:
                        jpg = eyes.jpeg
                        if jpg is not None and jpg is not last:
                            self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n")
                            last = jpg
                        time.sleep(0.03)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        print(f"camera view: http://{socket.gethostname()}.local:{port}/  (or the Pi's IP)")


# ---------------------------------------------------------------- main loops

class Steady:
    """Counts how long the same reading has held, forgiving a few dropped frames."""

    def __init__(self, misses=3):
        self.allowed, self.value, self.count, self.missed = misses, None, 0, 0

    def update(self, v):
        if v is not None and v == self.value:
            self.count, self.missed = self.count + 1, 0
        elif v is None and self.value is not None and self.missed < self.allowed:
            self.missed += 1                    # blink: keep the streak
        else:
            self.value, self.count, self.missed = v, (1 if v is not None else 0), 0
        return self.value, self.count


def run_camera(fridge, eyes, names):
    state, item, since = "idle", None, 0.0
    steady = Steady()
    frames, fps_t = 0, time.time()
    print("Hold an item up to the camera")
    while True:
        eyes.grab()
        fridge.check()
        frames += 1
        if time.time() - fps_t > 10:
            print(f"  ({frames / (time.time() - fps_t):.1f} fps)")
            frames, fps_t = 0, time.time()

        if state == "idle":
            seen, count = steady.update(eyes.food())
            status = f"I see: {seen}..." if seen else "Hold an item up to the camera"
            if count >= HOLD_FRAMES:
                state, item, since, steady = "claim", seen, time.time(), Steady()
                who = "  ".join(f"{i + 1}={n}" for i, n in enumerate(names))
                print(f"Got {item}. Fingers to claim: {who}   open palm = used up")

        elif state == "claim":
            n, count = steady.update(eyes.fingers())
            status = f"{item}: show fingers ({n if n is not None else '-'})  1-{len(names)}=owner  5=used up"
            done = False
            if count >= FINGER_FRAMES and n:
                if n == 5:
                    fridge.remove(item)
                    done = True
                elif n <= len(names):
                    fridge.add(item, n)
                    done = True
            if done:
                state, since = "clear", time.time()
            elif time.time() - since > CLAIM_TIMEOUT:
                fridge.event(f"no claim for {item}, ignored")
                state, since = "clear", time.time()

        elif state == "clear":
            # Give the person a moment to take the item away so it isn't logged twice.
            status = "Done! Take the item away"
            if time.time() - since > 3 and (eyes.food() is None or time.time() - since > 6):
                state, steady = "idle", Steady()
                print("Hold an item up to the camera")

        eyes.render(status)


def run_fake(fridge, names):
    """Typed events instead of the camera, to test the logic without a Pi."""
    print("fake mode: 'item banana', 'fingers 2', 'palm', 'list'")
    import queue
    import threading
    lines = queue.Queue()
    threading.Thread(target=lambda: [lines.put(l) for l in sys.stdin], daemon=True).start()
    item = None
    while True:
        fridge.check()
        try:
            line = lines.get(timeout=0.5)
        except queue.Empty:
            continue
        words = line.split(maxsplit=1)
        if not words:
            continue
        cmd, arg = words[0], (words[1].strip() if len(words) > 1 else "")
        if cmd == "item":
            item = arg if arg in SHELF_LIFE else None
            print(f"Got {item}. fingers 1-{len(names)} to claim, palm = used up" if item else "not a fridge item")
        elif cmd in ("fingers", "palm") and item:
            n = 5 if cmd == "palm" else int(arg)
            if n == 5:
                fridge.remove(item)
            elif 1 <= n <= len(names):
                fridge.add(item, n)
            item = None
        elif cmd == "list":
            fridge.show_list()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--names", default="Roommate 1,Roommate 2,Roommate 3", help="comma-separated, up to 4")
    ap.add_argument("--day-seconds", type=float, default=86400, help="real seconds per fridge day (demo: 30)")
    ap.add_argument("--model", default=str(DEFAULT_MODEL))
    ap.add_argument("--conf", type=float, default=0.45, help="YOLO confidence for items")
    ap.add_argument("--show", action="store_true", help="open a camera window (needs a display / VNC)")
    ap.add_argument("--web", type=int, nargs="?", const=8000, default=0,
                    help="serve the camera view at http://<pi>:8000/ (or the port given)")
    ap.add_argument("--fake", action="store_true", help="typed events, no camera")
    ap.add_argument("--preview", action="store_true", help="just stream the camera (implies --web) to aim it")
    ap.add_argument("--reset", action="store_true", help="empty the fridge first")
    args = ap.parse_args()

    names = [n.strip() for n in args.names.split(",") if n.strip()][:4]
    if args.reset and STORE.exists():
        STORE.unlink()
    fridge = Fridge(names, args.day_seconds, connect_mqtt())
    fridge.save()
    print(f"{len(fridge.items)} items in the fridge; 1 day = {args.day_seconds:g}s")
    fridge.show_list()

    try:
        if args.preview:
            eyes = Eyes(args.model, args.show, args.conf, args.web or 8000)
            print("preview: live camera only, nothing is logged. Ctrl-C to stop")
            while True:
                eyes.grab()
                eyes.render("Preview: aim the camera")
        elif args.fake:
            run_fake(fridge, names)
        else:
            run_camera(fridge, Eyes(args.model, args.show, args.conf, args.web), names)
    except KeyboardInterrupt:
        print("\nbye")


if __name__ == "__main__":
    main()
