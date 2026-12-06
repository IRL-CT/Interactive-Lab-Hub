#!/usr/bin/env python3
"""LED strip test: pink, gold, periwinkle, then a white dot running along the strip.

Stop the mirror first (it uses the same pin), then run:
    cd ~/Interactive-Lab-Hub/FinalProject/MagicMirror/modules/MMM-LilyMirror/hardware
    .venv/bin/python led_test.py            # GPIO2, 300 LEDs
    .venv/bin/python led_test.py D2 75 0.3  # pin, LED count, brightness
"""
import sys
import time

import board
import neopixel

pin = sys.argv[1] if len(sys.argv) > 1 else "D2"
count = int(sys.argv[2]) if len(sys.argv) > 2 else 300
bright = float(sys.argv[3]) if len(sys.argv) > 3 else 0.3

px = neopixel.NeoPixel(getattr(board, pin), count, auto_write=False, brightness=bright)
try:
    for name, c in (("pink", (255, 120, 175)), ("gold", (255, 196, 110)), ("periwinkle", (150, 160, 255))):
        print("now:", name, flush=True)
        px.fill(c)
        px.show()
        time.sleep(4)
    print("now: moving white dot", flush=True)
    for i in range(count * 2):
        px.fill((0, 0, 0))
        px[i % count] = (255, 255, 255)
        px.show()
        time.sleep(0.05)
finally:
    px.fill((0, 0, 0))
    px.show()
    print("off")
