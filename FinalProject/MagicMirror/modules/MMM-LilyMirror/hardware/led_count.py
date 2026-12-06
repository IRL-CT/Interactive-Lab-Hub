#!/usr/bin/env python3
"""Find how many LEDs the strip has.

Lights up to MAX LEDs: dim white for each LED, red every 10th, green every
50th, blue for the last one. Where the light stops on the strip is the count.

Stop the mirror first (it uses the same pin), then:
    .venv/bin/python led_count.py            # GPIO2, up to 300 LEDs, 60 s
    .venv/bin/python led_count.py D2 300 60  # pin, max LEDs, seconds
"""
import sys
import time

import board
import neopixel

pin = sys.argv[1] if len(sys.argv) > 1 else "D2"
count = int(sys.argv[2]) if len(sys.argv) > 2 else 300
secs = float(sys.argv[3]) if len(sys.argv) > 3 else 60

px = neopixel.NeoPixel(getattr(board, pin), count, auto_write=False, brightness=1.0)
for i in range(count):
    n = i + 1  # LEDs counted from 1
    if n == count:
        px[i] = (0, 0, 120)      # blue: the last one driven
    elif n % 50 == 0:
        px[i] = (0, 120, 0)      # green: 50, 100, 150 …
    elif n % 10 == 0:
        px[i] = (120, 0, 0)      # red: 10, 20, 30 …
    else:
        px[i] = (12, 12, 12)     # dim white
try:
    px.show()
    print(f"lighting up to {count} LEDs for {secs:.0f} s – note where the light stops", flush=True)
    time.sleep(secs)
finally:
    px.fill((0, 0, 0))
    px.show()
    print("off")
