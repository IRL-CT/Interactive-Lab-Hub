"""Raspberry Jam touch pads: the copper pads on the disc, read by the MPR121.

The disc has 8 pads wired in 4 neighbouring pairs; each pair is one MPR121 electrode
and works like a button with its own function:

    stop     hold to freeze the record; let go and it keeps playing
    scratch  each touch is one scratch stroke (back, then forward): tap or rub fast to scratch
    roll     hold to repeat a tiny slice of the beat (stutter); let go to continue
    rewind   touch once: the record spins backwards fast for a moment, then plays on

Change PAD_FUNCTIONS to match which electrode number each pair is wired to
(hw_test.py prints the numbers as you touch them).
"""
import math

import adafruit_mpr121

import hardware as hw

PAD_FUNCTIONS = {1: "stop", 2: "scratch", 3: "roll", 4: "rewind"}

SCRATCH_TIME = 0.25    # seconds per scratch stroke
SCRATCH_SPEED = 4.0    # peak record speed during a stroke (x normal)
ROLL_BEATS = 0.5       # length of the repeated slice while rolling
ROLL_SECONDS_NO_BPM = 0.25
REWIND_TIME = 0.8      # seconds of spinning backwards
REWIND_SPEED = 5.0     # how fast it spins backwards (x normal)


class TouchPads:
    def __init__(self, i2c, deck):
        self.mpr = adafruit_mpr121.MPR121(i2c, address=hw.ADDR["mpr121"])
        self.deck = deck
        self._prev = set()
        self._stroke_start = None
        self._rewind_until = 0.0
        self._saved_loop = None
        self._rolling = False

    def _touched(self):
        bits = self.mpr.touched()  # one I2C read for all 12 electrodes
        return {name for pin, name in PAD_FUNCTIONS.items() if bits & (1 << pin)}

    def update(self, now, bpm):
        """Read the pads and apply their effects.

        Returns (platter, tag): platter is the record speed the pads want, or None to
        leave it alone; tag is a short label for the screens ('' when nothing is active).
        """
        down = self._touched()
        pressed = down - self._prev
        released = self._prev - down
        self._prev = down
        deck = self.deck

        if "scratch" in pressed:
            self._stroke_start = now
        if "rewind" in pressed:
            self._rewind_until = now + REWIND_TIME
        if "roll" in pressed and not self._rolling:
            self._saved_loop = deck.loop
            deck.loop_on(ROLL_BEATS * 60 / bpm if bpm else ROLL_SECONDS_NO_BPM)
            self._rolling = True
        if "roll" in released and self._rolling:
            deck.loop = self._saved_loop  # back to the FX loop if one was on, else none
            self._rolling = False

        # Record speed, most important first.
        if "stop" in down:
            return 0.0, "HOLD"
        if now < self._rewind_until:
            return -REWIND_SPEED, "REWIND"
        if self._stroke_start is not None:
            t = now - self._stroke_start
            if t < SCRATCH_TIME:
                # one smooth back-and-forth: backwards first, ends where it started
                return -SCRATCH_SPEED * math.sin(2 * math.pi * t / SCRATCH_TIME), "SCRATCH"
            self._stroke_start = None
        return None, ("ROLL" if self._rolling else "")
