#!/usr/bin/env python3
"""Hardware bridge for MMM-LilyMirror (Raspberry Pi 5).

  * two push buttons (gpiozero)           -> {"type":"button","button":"A"}
  * addressable LED strip around the arch <- {"cmd":"led","color":[r,g,b],"brightness":0..1}
  (voice recognition lives in voice_listener.py)

Talks JSON lines over stdin/stdout with node_helper.js. Every part is optional:
if a library or device is missing it logs a status message and keeps going,
so the mirror still works with keyboard A/B on a laptop.

Run it by hand to test the wiring:
    python3 mirror_hw.py --test-leds
    python3 mirror_hw.py            # then press the buttons; type {"cmd":"led","color":[255,0,100],"brightness":1}
"""

import argparse
import json
import math
import sys
import threading
import time

out_lock = threading.Lock()


def emit(obj):
    with out_lock:
        sys.stdout.write(json.dumps(obj) + "\n")
        sys.stdout.flush()


def status(msg):
    emit({"type": "status", "message": msg})


# ── buttons ─────────────────────────────────────────────────────────
def setup_buttons(pin_a, pin_b, pin_c=None):
    try:
        from gpiozero import Button
    except Exception as e:  # noqa: BLE001
        status(f"buttons disabled (gpiozero unavailable: {e})")
        return []
    buttons = []
    for name, pin in (("A", pin_a), ("B", pin_b), ("C", pin_c)):
        if pin is None:
            continue
        try:
            b = Button(pin, pull_up=True, bounce_time=0.05)
            b.when_pressed = lambda n=name: emit({"type": "button", "button": n})
            buttons.append(b)
            status(f"button {name} on GPIO{pin}")
        except Exception as e:  # noqa: BLE001
            status(f"button {name} on GPIO{pin} unavailable: {e}")
    return buttons


# ── LED strip ───────────────────────────────────────────────────────
class Strip:
    """Wraps whichever Pi 5 WS2812 driver is installed."""

    def __init__(self, backend, pin, spi, count):
        self.count = count
        self.write = None
        self.name = "none"
        order = ["neopixel", "pi5neo"] if backend == "auto" else [backend]
        for b in order:
            try:
                if b == "neopixel":
                    # pip install Adafruit-Blinka-Raspberry-Pi5-Neopixel adafruit-circuitpython-neopixel
                    import board
                    import neopixel
                    px = neopixel.NeoPixel(getattr(board, pin), count, auto_write=False, brightness=1.0)

                    def write(cols, px=px):
                        for i, c in enumerate(cols):
                            px[i] = c
                        px.show()

                    self.write, self.name = write, f"neopixel on {pin}"
                elif b == "pi5neo":
                    # pip install pi5neo   (data on SPI MOSI = GPIO10, physical pin 19)
                    from pi5neo import Pi5Neo
                    neo = Pi5Neo(spi, count, 800)

                    def write(cols, neo=neo):
                        for i, (r, g, bl) in enumerate(cols):
                            neo.set_led_color(i, r, g, bl)
                        neo.update_strip()

                    self.write, self.name = write, f"pi5neo on {spi}"
                if self.write:
                    break
            except Exception as e:  # noqa: BLE001
                status(f"LED backend {b} unavailable: {e}")
        status(f"LED strip: {self.name}" if self.write else "LED strip disabled (no driver) – screen outline only")

    def show(self, cols):
        if self.write:
            try:
                self.write(cols)
            except Exception as e:  # noqa: BLE001
                status(f"LED write failed: {e}")
                self.write = None


def lit(i, n, fill, side):
    """Is LED i on? fill None = whole strip; otherwise that share of it,
    climbing from both ends of the arch ("both") or from the start."""
    if fill is None:
        return True
    if side == "both":
        half = fill * n / 2
        return i < half or i >= n - half
    return i < fill * n


def led_loop(strip, state, max_b):
    """Ease the strip toward the target colour/brightness, with a soft shimmer
    travelling around the arch like the on-screen outline. During a countdown
    only part of the strip is lit, and each newly lit LED fades in."""
    cur_col = [0.0, 0.0, 0.0]
    cur_b = 0.0
    on = [1.0] * strip.count  # per-LED fade 0..1
    t0 = time.time()
    last = None
    while True:
        with state["lock"]:
            tgt_col, tgt_b = state["color"], state["brightness"]
            fill, side = state["fill"], state["from"]
        k = 0.3  # the sketch already eases its colour; this just smooths the 50 ms steps
        cur_col = [c + (tc - c) * k for c, tc in zip(cur_col, tgt_col)]
        cur_b += (tgt_b - cur_b) * k
        t = time.time() - t0
        level = (cur_b ** 2.2) * max_b  # gamma: perceived brightness steps feel even
        cols = []
        for i in range(strip.count):
            on[i] += ((1.0 if lit(i, strip.count, fill, side) else 0.0) - on[i]) * 0.35
            shimmer = 0.85 + 0.15 * math.sin(i * 0.3 - t * 2.2)
            s = level * shimmer * on[i]
            cols.append(tuple(int(max(0, min(255, c * s))) for c in cur_col))
        if cols != last:
            strip.show(cols)
            last = cols
        time.sleep(0.02)


# ── main ────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--button-a", type=int, default=17)
    ap.add_argument("--button-b", type=int, default=27)
    ap.add_argument("--button-c", type=int, default=None, help="optional third button (Stretch)")
    ap.add_argument("--led-backend", default="auto")
    ap.add_argument("--led-pin", default="D18")
    ap.add_argument("--led-spi", default="/dev/spidev0.0")
    ap.add_argument("--led-count", type=int, default=75)
    ap.add_argument("--led-max", type=float, default=0.6)
    ap.add_argument("--test-leds", action="store_true", help="cycle pink → gold → periwinkle → off and exit")
    args = ap.parse_args()

    state = {"lock": threading.Lock(), "color": [0, 0, 0], "brightness": 0.0, "fill": None, "from": "both"}

    strip = Strip(args.led_backend, args.led_pin, args.led_spi, args.led_count) if args.led_backend != "none" else None
    if strip:
        threading.Thread(target=led_loop, args=(strip, state, args.led_max), daemon=True).start()

    if args.test_leds:
        for col in ([255, 120, 175], [255, 196, 110], [150, 150, 255], [0, 0, 0]):
            with state["lock"]:
                state["color"], state["brightness"] = col, 1.0 if any(col) else 0.0
            time.sleep(3)
        return

    buttons = setup_buttons(args.button_a, args.button_b, args.button_c)  # noqa: F841 (keep references alive)

    for line in sys.stdin:
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        with state["lock"]:
            if msg.get("cmd") == "led":
                state["color"] = list(msg.get("color", [0, 0, 0]))
                state["brightness"] = float(msg.get("brightness", 0))
                fill = msg.get("fill")
                state["fill"] = None if fill is None else max(0.0, min(1.0, float(fill)))
                state["from"] = msg.get("from", "both")


if __name__ == "__main__":
    main()
