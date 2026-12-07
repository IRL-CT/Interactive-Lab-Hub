"""Raspberry Jam hardware: I2C addresses and small wrappers for each Qwiic part.

Chain: PiTFT Qwiic port -> red button -> green button -> NeoSlider -> MPR121 touch sensor -> FX button 1 -> FX button 2
(encoder and OLED are also on the chain; order doesn't matter electrically)
(Every Qwiic button ships as 0x6F, so each extra one needs its address changed: see set_button_address.py.)
"""
import time

import board
import qwiic_button
import adafruit_ssd1306
from adafruit_seesaw import seesaw, rotaryio, digitalio, neopixel
from adafruit_seesaw.analoginput import AnalogInput
from PIL import Image, ImageDraw, ImageFont

ADDR = {
    "slider": 0x30,   # Adafruit NeoSlider (tempo)
    "encoder": 0x36,  # Adafruit I2C rotary encoder (volume)
    "oled": 0x3C,     # SparkFun Qwiic OLED 128x32 (BPM)
    "mpr121": 0x5A,   # Adafruit MPR121 touch sensor (copper ring + pads)
    "fx2": 0x6C,      # FX button next to the touch sensor: air horn (changed from 0x6F)
    "play": 0x6D,     # green Qwiic button (changed from 0x6F)
    "stop": 0x6E,     # red Qwiic button (changed from 0x6F)
    "fx1": 0x6F,      # FX button at the end of the chain: next track (default address)
}

FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def i2c_bus():
    return board.I2C()


def scan(i2c):
    """Return the set of I2C addresses currently on the bus."""
    while not i2c.try_lock():
        pass
    try:
        return set(i2c.scan())
    finally:
        i2c.unlock()


def _seesaw(i2c, addr, tries=3):
    """Connect to a seesaw board (encoder, NeoSlider), retrying if it answers garbage at startup."""
    for attempt in range(tries):
        try:
            return seesaw.Seesaw(i2c, addr=addr)
        except RuntimeError:
            if attempt == tries - 1:
                raise
            time.sleep(0.2)


class Button:
    """SparkFun Qwiic button with press-edge detection and an LED."""

    def __init__(self, addr):
        self._b = qwiic_button.QwiicButton(addr)
        if not self._b.begin():
            raise RuntimeError(f"Qwiic button not found at {hex(addr)}")
        self._was_down = False
        self._led = None

    def is_down(self):
        return self._b.is_button_pressed()

    def was_pressed(self):
        """True once per press (on the moment it goes down)."""
        down = self.is_down()
        edge = down and not self._was_down
        self._was_down = down
        return edge

    @property
    def held(self):
        """Whether the button was down at the last was_pressed() check (no extra I2C read)."""
        return self._was_down

    def led(self, on, brightness=255):
        if on == self._led:  # only talk to the button when the LED changes
            return
        self._b.LED_on(brightness) if on else self._b.LED_off()
        self._led = on


class Encoder:
    """Adafruit I2C rotary encoder. Clockwise counts up."""

    def __init__(self, i2c, addr=ADDR["encoder"]):
        ss = _seesaw(i2c, addr)
        ss.pin_mode(24, ss.INPUT_PULLUP)
        self._btn = digitalio.DigitalIO(ss, 24)
        self._enc = rotaryio.IncrementalEncoder(ss)
        self._last = self.position()
        self._was_down = False

    def position(self):
        return -self._enc.position

    def delta(self):
        """Detents turned since the last call (+ clockwise, - counterclockwise)."""
        pos = self.position()
        d = pos - self._last
        self._last = pos
        return d

    def is_down(self):
        return not self._btn.value

    def was_pressed(self):
        down = self.is_down()
        edge = down and not self._was_down
        self._was_down = down
        return edge


class Slider:
    """Adafruit NeoSlider. value() is 0.0-1.0 (flipped from the raw reading to suit our layout)."""

    def __init__(self, i2c, addr=ADDR["slider"]):
        ss = _seesaw(i2c, addr)
        self._pot = AnalogInput(ss, 18)
        self._px = neopixel.NeoPixel(ss, 14, 4, brightness=0.3, auto_write=False)
        self._lit = None

    def value(self):
        return (1023 - self._pot.value) / 1023

    def show_level(self, level, color=(0, 255, 80)):
        """Light 0-4 LEDs, filling from the 0.0 end of the slider."""
        lit = round(level * 4)
        if (lit, color) == self._lit:
            return
        self._px.fill(0)
        for i in range(lit):
            self._px[3 - i] = color
        self._px.show()
        self._lit = (lit, color)

    def off(self):
        self._px.fill(0)
        self._px.show()
        self._lit = None


class Oled:
    """SparkFun Qwiic OLED: show() = one big line + one small line; big() = one word filling the screen."""

    def __init__(self, i2c, addr=ADDR["oled"], width=128, height=32):
        self._d = adafruit_ssd1306.SSD1306_I2C(width, height, i2c, addr=addr)
        self._big = ImageFont.truetype(FONT_PATH, 18)
        self._small = ImageFont.truetype(FONT_PATH, 10)
        self._fonts = {}
        self._last = None

    def show(self, big, small=""):
        if (big, small) == self._last:  # redrawing is slow over I2C, so skip repeats
            return
        img = Image.new("1", (self._d.width, self._d.height))
        draw = ImageDraw.Draw(img)
        draw.text((0, -2), big, font=self._big, fill=255)
        if small:
            draw.text((0, 21), small, font=self._small, fill=255)
        self._d.image(img)
        self._d.show()
        self._last = (big, small)

    def big(self, text):
        """Fill the whole screen with one word (e.g. ROLL), as large as fits, centered."""
        if ("BIG", text) == self._last:
            return
        w, h = self._d.width, self._d.height
        img = Image.new("1", (w, h))
        draw = ImageDraw.Draw(img)
        for size in range(h + 4, 7, -1):  # biggest font that fits
            font = self._fonts.get(size) or self._fonts.setdefault(size, ImageFont.truetype(FONT_PATH, size))
            left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
            if right - left <= w - 2 and bottom - top <= h - 2:
                break
        draw.text(((w - (right - left)) // 2 - left, (h - (bottom - top)) // 2 - top), text, font=font, fill=255)
        self._d.image(img)
        self._d.show()
        self._last = ("BIG", text)

    def clear(self):
        self._d.fill(0)
        self._d.show()
        self._last = None
