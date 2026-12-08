"""Drive the two demo boxes through one letter, end to end, and print what each recorded.

    python3 demo/drive.py          (from the project folder, with both demo boxes running)

The sending box's "camera" is the picture demo/view.jpg. This script calibrates
the empty box on the detector page, drops a card in by copying box-letter.jpg
over view.jpg, lets the card fall through the trapdoor (copies the empty box
back), then marks the printed letter collected on the receiving box.
"""
import json
import shutil
import time
import urllib.request
from pathlib import Path

SENDER, RECEIVER, DETECTOR, TOKEN = "http://127.0.0.1:8870", "http://127.0.0.1:8871", "http://127.0.0.1:8872", "demo"
DEMO = Path(__file__).parent


def call(base, path, payload=None, token=True):
    request = urllib.request.Request(base + path, headers={"X-Mailbox-Token": TOKEN} if token else {},
                                     data=json.dumps(payload).encode() if payload is not None else None)
    try:
        return json.load(urllib.request.urlopen(request, timeout=10))
    except urllib.error.HTTPError as e:
        return json.load(e)


def show(base, flow):
    d = call(base, "/api/status")
    for s in d["runs"][flow]["steps"] if d["runs"][flow] else []:
        print(f"   {s['key']:10} {s['state']:8} {s['took'] or 0:5.2f} s  {s['note']}")
    print(f"   trapdoor: {d['trapdoor']['at']} | flag: {d['flag']['at']} (up: {d['flag']['up']}) | "
          f"link: {d['link']['detail']} | printer: {d['printer']['detail']}")
    print(f"   letters: {[(l['id'], l['status']) for l in d['letters']]} | outbox {d['outbox']} | inbox {d['inbox']}")
    return d


def view(name):
    shutil.copy(DEMO / name, DEMO / "view.jpg.tmp")
    (DEMO / "view.jpg.tmp").replace(DEMO / "view.jpg")  # swapped in whole, never half-written


if __name__ == "__main__":
    view("box-empty.jpg")
    time.sleep(1.5)
    print("detector page, flip left-right (the webcam mirrors):", call(DETECTOR, "/flip", {"h": True, "v": False}, token=False))
    time.sleep(0.5)
    calibrated = call(DETECTOR, "/calibrate", {"roi": [300, 120, 680, 520]}, token=False)
    print("detector page, select the slot and calibrate the empty scene:", {k: calibrated.get(k) for k in ("calibrated", "roi", "error")})
    time.sleep(1)
    print("sending box:", call(SENDER, "/api/status")["watching"])

    print("\na card is dropped onto the trapdoor")
    view("box-letter.jpg")
    for _ in range(100):
        time.sleep(0.2)
        run = call(SENDER, "/api/status")["runs"]["sender"]
        drop = run and next(s for s in run["steps"] if s["key"] == "drop")
        if drop and drop["state"] in ("done", "failed", "skipped"):
            break
    view("box-empty.jpg")  # the trapdoor let the card fall
    print("sending box:")
    show(SENDER, "sender")

    for _ in range(50):
        time.sleep(0.2)
        run = call(RECEIVER, "/api/status")["runs"]["receiver"]
        if run and next(s for s in run["steps"] if s["key"] == "flag")["state"] != "pending":
            break
    print("receiving box:")
    show(RECEIVER, "receiver")
    print("   flag on the sending box, where it is wired:", call(SENDER, "/api/status")["flag"]["at"])

    print("\nreceiving box, letter collected:", call(RECEIVER, "/api/action", {"action": "collected"}))
    time.sleep(0.5)
    show(RECEIVER, "receiver")
    print("   flag on the sending box:", call(SENDER, "/api/status")["flag"]["at"])
    time.sleep(6)
    print("\nsending box after the cooldown:", call(SENDER, "/api/status")["watching"])
