"""Raspberry Jam touch pads: the copper pads on the disc, read by the MPR121.

The disc has 8 pads wired in 4 neighbouring pairs; each pair is one MPR121 electrode
and works like a button with its own function:

    stop     hold to freeze the record; let go and it keeps playing
    scratch  hold to scratch: the record rocks back and forth until you let go
    roll     hold to repeat a tiny slice of the beat (stutter); let go to continue
    rewind   hold to spin the record backwards fast; let go and it plays on from there

Change PAD_FUNCTIONS to match which electrode number each pair is wired to
(hw_test.py prints the numbers as you touch them).
"""
import math

import adafruit_mpr121

import hardware as hw

PAD_FUNCTIONS = {1: "stop", 2: "scratch", 3: "roll", 4: "rewind"}
LABELS = {"stop": "HOLD", "scratch": "SCRATCH", "roll": "ROLL", "rewind": "REWIND"}  # shown on the OLED

SCRATCH_TIME = 0.25    # seconds per back-and-forth scratch stroke
SCRATCH_SPEED = 4.0    # peak record speed during a stroke (x normal)
ROLL_BEATS = 1.0       # length of the repeated slice while rolling (1 beat)
ROLL_SECONDS_NO_BPM = 0.5
REWIND_SPEED = 5.0     # how fast it spins backwards while held (x normal)


class TouchPads:
    def __init__(self, i2c, deck):
        self.mpr = adafruit_mpr121.MPR121(i2c, address=hw.ADDR["mpr121"])
        self.deck = deck
        self._prev = set()
        self._stroke_start = None
        self._saved_loop = None
        self._rolling = False

    def _touched(self):
        bits = self.mpr.touched()  # one I2C read for all 12 electrodes
        return {name for pin, name in PAD_FUNCTIONS.items() if bits & (1 << pin)}

    def update(self, now, bpm):
        """Read the pads and apply their effects.

        Returns (platter, label): platter is the record speed the pads want, or None to
        leave it alone; label is what the OLED shows (a LABELS value, or '' when no pad is active).
        """
        down = self._touched()
        pressed = down - self._prev
        released = self._prev - down
        self._prev = down
        deck = self.deck

        if "scratch" in pressed:
            self._stroke_start = now   # strokes are timed from the moment you touch
        if "roll" in pressed and not self._rolling:
            self._saved_loop = deck.loop
            deck.loop_on(ROLL_BEATS * 60 / bpm if bpm else ROLL_SECONDS_NO_BPM)
            self._rolling = True
        if "roll" in released and self._rolling:
            deck.loop = self._saved_loop  # back to the FX loop if one was on, else none
            self._rolling = False

        # Record speed, most important first.
        # Record speed and OLED label while a pad is held, most important first.
        if "stop" in down:
            return 0.0, LABELS["stop"]
        if "rewind" in down:
            return -REWIND_SPEED, LABELS["rewind"]
        if "scratch" in down:
            # smooth back-and-forth strokes, backwards first; each one ends where it started
            t = now - self._stroke_start
            return -SCRATCH_SPEED * math.sin(2 * math.pi * t / SCRATCH_TIME), LABELS["scratch"]
        return None, (LABELS["roll"] if self._rolling else "")
