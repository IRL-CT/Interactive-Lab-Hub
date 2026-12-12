# The Era Phonograph
# Slide to tune through NYC history. Static between eras, a clip fades in
# when you land on one. Turn the knob for volume. Press either PiTFT button
# (or the knob) to pause. The PiTFT shows the year like a radio dial.
#
# Run: python era_phonograph.py
# Clips go in clips/ as <year>.ogg (made by prepare_audio.py).
# Captions come from eras.json.
#
# Tuning input: a slide pot on an ADS1115 (A0), or an Adafruit NeoSlider.
# Without any slider it still works: the knob tunes, the buttons change volume.

import glob, json, os, time
import pygame

# Step 1: settings
STEPS_PER_ERA = 4          # knob clicks from one era to the next (if no slider)
CLEAR_ZONE = 0.20          # how close (in eras) counts as fully tuned in
FADE_ZONE = 0.40           # past this distance you only hear static
REVERSE_SLIDER = False     # flip if sliding right goes back in time
SLIDER_LEFT = 0.0          # voltage at the far left the box lets you reach
SLIDER_RIGHT = 3.19         # voltage at the far right the box lets you reach
HERE = os.path.dirname(os.path.abspath(__file__))

# Step 2: load the eras from the clips folder
files = sorted(glob.glob(os.path.join(HERE, "clips", "*.ogg")))
eras = [(int(os.path.basename(f)[:4]), f) for f in files]
if not eras:
    raise SystemExit("No clips found. Put files like clips/1924.ogg in the clips folder.")
captions = {}
if os.path.exists(os.path.join(HERE, "eras.json")):
    for y, cfg in json.load(open(os.path.join(HERE, "eras.json"))).items():
        captions[y] = cfg if isinstance(cfg, str) else cfg.get("caption", "")
N = len(eras)
print("Eras:", [y for y, _ in eras])

# Step 3: audio (static loops on one channel, the clip on another)
pygame.mixer.init(frequency=22050, channels=1)
static = pygame.mixer.Sound(os.path.join(HERE, "static.wav"))
static_ch = pygame.mixer.Channel(0)
clip_ch = pygame.mixer.Channel(1)
static_ch.play(static, loops=-1)
sounds = {}

def play_era(i):
    path = eras[i][1]
    if path not in sounds:
        sounds[path] = pygame.mixer.Sound(path)
    clip_ch.play(sounds[path], loops=-1, fade_ms=600)

# Step 4: inputs
import board, digitalio
from adafruit_seesaw import seesaw, rotaryio
i2c = board.I2C()

slider = pixels = None
try:
    from adafruit_seesaw import neopixel
    slider = seesaw.Seesaw(i2c, addr=0x30)
    pixels = neopixel.NeoPixel(slider, 14, 4)
    pixels.brightness = 0.4
    print("Using the NeoSlider to tune.")
except Exception as e:
    print("No NeoSlider found:", e)

# Backup: a plain slide potentiometer read through an ADS1115 board (0x48)
ads_chan = None
if slider is None:
    try:
        try:
            from adafruit_ads1x15 import ADS1115, AnalogIn, ads1x15
            ads_chan = AnalogIn(ADS1115(i2c), ads1x15.Pin.A0)
        except ImportError:
            import adafruit_ads1x15.ads1115 as ADS
            from adafruit_ads1x15.analog_in import AnalogIn
            ads_chan = AnalogIn(ADS.ADS1115(i2c), ADS.P0)
        slider = "ads"
        print("Using a slide potentiometer on the ADS1115 to tune.")
    except Exception as e:
        print("No ADS1115 slider found:", e)

def read_slider():
    """Slider position from 0.0 (left) to 1.0 (right)."""
    if ads_chan is not None:
        v = (ads_chan.voltage - SLIDER_LEFT) / (SLIDER_RIGHT - SLIDER_LEFT)
        return max(0.0, min(1.0, v))
    return slider.analog_read(18) / 1023

encoder = knob = None
try:
    knob = seesaw.Seesaw(i2c, addr=0x36)
    encoder = rotaryio.IncrementalEncoder(knob)
    knob.pin_mode(24, knob.INPUT_PULLUP)      # the knob's push button
    print("Knob found:", "volume + pause" if slider else "tuning + pause")
except Exception as e:
    print("No knob found:", e)

btn_up = digitalio.DigitalInOut(board.D23); btn_up.switch_to_input(pull=digitalio.Pull.UP)
btn_down = digitalio.DigitalInOut(board.D24); btn_down.switch_to_input(pull=digitalio.Pull.UP)

# Step 5: display (Mini PiTFT)
from PIL import Image, ImageDraw, ImageFont
import adafruit_rgb_display.st7789 as st7789
bl = digitalio.DigitalInOut(board.D22); bl.switch_to_output(); bl.value = True
disp = st7789.ST7789(board.SPI(), cs=digitalio.DigitalInOut(board.D5),
                     dc=digitalio.DigitalInOut(board.D25), rst=None, baudrate=64000000,
                     width=135, height=240, x_offset=53, y_offset=40, rotation=90)
W, H = 240, 135
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
big = ImageFont.truetype(FONT, 56)
AMBER, DIM = (255, 176, 0), (90, 60, 0)

def fit_caption(d, text):
    """Shrink the caption until it fits; wrap to two lines if it is still too long."""
    for size in (16, 14, 12):
        f = ImageFont.truetype(FONT, size)
        if d.textbbox((0, 0), text, font=f)[2] <= W - 12:
            return [text], f
    f = ImageFont.truetype(FONT, 12)
    lines = [""]
    for w in text.split():
        test = (lines[-1] + " " + w).strip()
        if d.textbbox((0, 0), test, font=f)[2] <= W - 12:
            lines[-1] = test
        else:
            lines.append(w)
    return lines[:2], f

def draw(year, caption, signal, paused):
    img = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    text = str(year)
    box = d.textbbox((0, 0), text, font=big)
    d.text(((W - box[2]) / 2, 14), text, font=big, fill=AMBER if signal > 0.9 else DIM)
    lines, f = fit_caption(d, "PAUSED" if paused else caption)
    y = 84 if len(lines) == 1 else 80
    for line in lines:
        box = d.textbbox((0, 0), line, font=f)
        d.text(((W - box[2]) / 2, y), line, font=f, fill=AMBER)
        y += box[3] + 2
    for i in range(10):   # signal bar like an old tuning meter
        color = AMBER if i < signal * 10 else (40, 30, 0)
        d.rectangle((40 + i * 16, 118, 52 + i * 16, 128), fill=color)
    disp.image(img)

# Step 6: helpers for tuning
def tuning(x):
    """x is a position in eras (0 .. N-1). Returns nearest era and clip volume."""
    i = min(N - 1, max(0, round(x)))
    dist = abs(x - i)
    if dist <= CLEAR_ZONE:
        vol = 1.0
    elif dist >= FADE_ZONE:
        vol = 0.0
    else:
        vol = 1.0 - (dist - CLEAR_ZONE) / (FADE_ZONE - CLEAR_ZONE)
    lo = min(N - 1, int(x)); hi = min(N - 1, lo + 1)
    year = round(eras[lo][0] + (eras[hi][0] - eras[lo][0]) * (x - lo))
    if vol >= 1.0:
        year = eras[i][0]      # tuned in: show the exact era year
    return i, vol, year

# Step 7: main loop
x = 0.0                 # dial position in eras
knob_pos = 0            # tuning position in clicks (when there is no slider)
last_raw = None
volume = 0.7
paused = was_pressed = False
last_press = last_btn = 0
current = last_shown = None
smooth = None
try:
    while True:
        now = time.time()

        # knob turn: volume (with slider) or tuning (without)
        if encoder:
            raw = -encoder.position
            if last_raw is None:
                last_raw = raw
            delta, last_raw = raw - last_raw, raw
            if slider:
                volume = max(0.0, min(1.0, volume - 0.05 * delta))   # turn right = louder
            else:
                knob_pos = max(0, min((N - 1) * STEPS_PER_ERA, knob_pos + delta))

        # pause / resume: press the knob, or (with the slider) either PiTFT button
        pressed = encoder is not None and not knob.digital_read(24)
        if slider and (not btn_up.value or not btn_down.value):
            pressed = True
        if pressed and not was_pressed and now - last_press > 0.3:   # once per press
            paused = not paused
            pygame.mixer.pause() if paused else pygame.mixer.unpause()
            last_press = now
        was_pressed = pressed

        # PiTFT buttons: volume (backup when the knob is busy tuning)
        if not slider and now - last_btn > 0.15:
            if not btn_up.value:
                volume = min(1.0, volume + 0.05); last_btn = now
            elif not btn_down.value:
                volume = max(0.0, volume - 0.05); last_btn = now

        # where on the dial are we?
        if slider:
            v = read_slider()
            if REVERSE_SLIDER:
                v = 1 - v
            smooth = v if smooth is None else smooth * 0.7 + v * 0.3   # less jitter
            x = smooth * (N - 1)
        else:
            x = knob_pos / STEPS_PER_ERA

        i, vol, year = tuning(x)
        clip_ch.set_volume(vol * volume)
        static_ch.set_volume((1.0 - 0.85 * vol) * volume)
        if i != current:
            play_era(i)
            current = i

        caption = captions.get(str(eras[i][0]), "") if vol >= 1.0 else "~ ~ ~"
        shown = (year, caption, round(vol, 1), paused)
        if shown != last_shown:
            draw(year, caption, vol, paused)
            if pixels:
                glow = 0 if paused else vol
                pixels.fill((int(255 * glow), int(140 * glow), 0))
            last_shown = shown
        time.sleep(0.02)
except KeyboardInterrupt:
    pygame.mixer.stop()
    disp.image(Image.new("RGB", (W, H), (0, 0, 0)))
    if pixels:
        pixels.fill((0, 0, 0))
