"""Raspberry Jam PiTFT screen (Adafruit Mini PiTFT 1.14", 240x135, landscape).

    +------------------------------------------+
    | > 01 funky                    98.0 BPM   |  current track, play/stop, live BPM
    |   ||| |||||| ||  ^  ||| ||||| || |||     |  scrolling waveform, playhead in the middle
    |   ||| |||||| ||  |  ||| ||||| || |||     |  (6 seconds of audio; moves backwards when scratching)
    | [=======|-------------------------]      |  whole-track overview
    | 1:02 / 3:45                              |
    | NEXT  02 house           124 BPM  F maj  |  next track's BPM and key
    +------------------------------------------+

Runs in its own thread at a modest frame rate so drawing never slows the controls.
Stop the class info screen first, or both will fight over the display:
    sudo systemctl stop piscreen.service
"""
import subprocess
import threading
import time

import board
import digitalio
import numpy as np
import adafruit_rgb_display.st7789 as st7789
from PIL import Image, ImageDraw, ImageFont

W, H = 240, 135
FPS = 12
ROTATION = 270               # 90 = the class default; 270 = upside down (how it's mounted on the deck)
WAVE_PX_PER_SEC = 40          # waveform zoom: 240 px = 6 seconds
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

BG = (10, 10, 18)
WAVE_AHEAD = (0, 200, 255)    # not yet played
WAVE_PAST = (0, 90, 130)      # already played
PLAYHEAD = (255, 140, 0)
TEXT = (235, 235, 235)
DIM = (130, 130, 150)
PLAY_GREEN = (40, 220, 90)
STOP_RED = (230, 50, 50)

WAVE_TOP, WAVE_BOTTOM = 22, 82
OVERVIEW_TOP, OVERVIEW_BOTTOM = 87, 99


def piscreen_running():
    try:
        out = subprocess.run(["systemctl", "is-active", "piscreen.service"],
                             capture_output=True, text=True, timeout=2)
        return out.stdout.strip() == "active"
    except Exception:
        return False


def fmt_time(sec):
    sec = max(0, int(sec))
    return f"{sec // 60}:{sec % 60:02d}"


def peaks(track, samplerate, bins_per_sec=None, n_bins=None):
    """Loudness envelope of a track: the max level in each bin, scaled to 0-1."""
    mono = np.abs(track).max(axis=1)
    if n_bins is None:
        size = max(1, int(samplerate / bins_per_sec))
    else:
        size = max(1, len(mono) // n_bins)
    n = len(mono) // size
    p = mono[: n * size].reshape(n, size).max(axis=1)
    top = p.max() or 1.0
    return p / top, size


class Screen:
    def __init__(self, deck):
        if piscreen_running():
            print("Note: piscreen.service is running and will fight over the PiTFT. "
                  "Run: sudo systemctl stop piscreen.service")
        self.deck = deck
        self._disp = st7789.ST7789(
            board.SPI(),
            cs=digitalio.DigitalInOut(board.D5),
            dc=digitalio.DigitalInOut(board.D25),
            rst=None,
            baudrate=64000000,
            width=135, height=240, x_offset=53, y_offset=40,
        )
        self._backlight = digitalio.DigitalInOut(board.D22)
        self._backlight.switch_to_output()
        self._backlight.value = True

        self._f_title = ImageFont.truetype(FONT_BOLD, 15)
        self._f_small = ImageFont.truetype(FONT, 12)
        self._f_small_bold = ImageFont.truetype(FONT_BOLD, 12)

        self._lock = threading.Lock()
        self._current = {"name": "", "bpm": None}
        self._next = None
        self._wave = None        # (peaks, samples per bin) for the scrolling waveform
        self._overview = None    # (peaks, samples per bin) for the whole-track bar
        self._mode = ""
        self._running = False
        self._thread = None

    # ---- called from main.py -----------------------------------------------
    def set_track(self, current, next_track, track, samplerate):
        """Call after loading a track. next_track is a playlist entry or None."""
        wave = peaks(track, samplerate, bins_per_sec=WAVE_PX_PER_SEC)
        overview = peaks(track, samplerate, n_bins=W)
        with self._lock:
            self._current, self._next = current, next_track
            self._wave, self._overview = wave, overview

    def set_mode(self, mode):
        self._mode = mode

    def start(self):
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=1)
        self._disp.image(Image.new("RGB", (W, H)), ROTATION)
        self._backlight.value = False

    # ---- drawing ---------------------------------------------------------------
    def _run(self):
        frame = 1 / FPS
        while self._running:
            t0 = time.monotonic()
            try:
                self._disp.image(self._draw(), ROTATION)
            except Exception as e:  # never let a drawing bug kill the deck
                print(f"\nscreen error: {e}")
            time.sleep(max(0, frame - (time.monotonic() - t0)))

    def _draw(self):
        deck = self.deck
        with self._lock:
            cur, nxt, wave, overview = self._current, self._next, self._wave, self._overview

        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)

        # Top row: play/stop, track name, live BPM
        if deck.playing:
            d.polygon([(4, 4), (4, 16), (14, 10)], fill=PLAY_GREEN)
        else:
            d.rectangle((4, 5, 13, 14), fill=STOP_RED)
        bpm = cur.get("bpm")
        bpm_text = f"{bpm * deck.tempo:.1f} BPM" if bpm else f"{deck.tempo:.0%}"
        bpm_w = d.textlength(bpm_text, font=self._f_small_bold)
        d.text((W - bpm_w - 3, 3), bpm_text, font=self._f_small_bold, fill=PLAYHEAD)
        d.text((19, 1), self._fit(d, cur.get("name", ""), self._f_title, W - bpm_w - 26),
               font=self._f_title, fill=TEXT)

        # Scrolling waveform, playhead fixed in the middle
        if wave is not None and deck.samplerate:
            p, size = wave
            mid_y = (WAVE_TOP + WAVE_BOTTOM) // 2
            half_h = (WAVE_BOTTOM - WAVE_TOP) // 2
            center = int(deck.pos / size)
            for x in range(W):
                b = center - W // 2 + x
                if 0 <= b < len(p):
                    h = max(1, int(p[b] * half_h))
                    d.line((x, mid_y - h, x, mid_y + h), fill=WAVE_PAST if x < W // 2 else WAVE_AHEAD)
            d.line((W // 2, WAVE_TOP - 2, W // 2, WAVE_BOTTOM + 2), fill=PLAYHEAD, width=2)

        # Whole-track overview with progress
        if overview is not None and deck.track is not None:
            p, size = overview
            mid_y = (OVERVIEW_TOP + OVERVIEW_BOTTOM) // 2
            half_h = (OVERVIEW_BOTTOM - OVERVIEW_TOP) // 2
            played_x = int(deck.pos / max(1, len(deck.track)) * W)
            for x in range(min(W, len(p))):
                h = max(1, int(p[x] * half_h))
                d.line((x, mid_y - h, x, mid_y + h), fill=WAVE_PAST if x < played_x else DIM)
            d.line((played_x, OVERVIEW_TOP - 1, played_x, OVERVIEW_BOTTOM + 1), fill=PLAYHEAD)

        # Time and mode
        d.text((3, 101), f"{fmt_time(deck.seconds())} / {fmt_time(deck.length())}",
               font=self._f_small, fill=DIM)
        if self._mode:
            mw = d.textlength(self._mode, font=self._f_small)
            d.text((W - mw - 3, 101), self._mode, font=self._f_small, fill=DIM)

        # Next track: name, BPM, key
        d.line((0, 116, W, 116), fill=(50, 50, 70))
        d.text((3, 119), "NEXT", font=self._f_small_bold, fill=PLAYHEAD)
        if nxt:
            info = "  ".join(s for s in (f"{nxt['bpm']} BPM" if nxt.get("bpm") else "",
                                         str(nxt.get("key", ""))) if s)
            info_w = d.textlength(info, font=self._f_small_bold)
            d.text((W - info_w - 3, 119), info, font=self._f_small_bold, fill=TEXT)
            d.text((40, 119), self._fit(d, nxt["name"], self._f_small, W - info_w - 48),
                   font=self._f_small, fill=TEXT)
        else:
            d.text((40, 119), "—", font=self._f_small, fill=DIM)
        return img

    @staticmethod
    def _fit(d, text, font, max_w):
        """Shorten text with … until it fits in max_w pixels."""
        if d.textlength(text, font=font) <= max_w:
            return text
        while text and d.textlength(text + "…", font=font) > max_w:
            text = text[:-1]
        return text + "…"
