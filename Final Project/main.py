"""Raspberry Jam: run the deck.

    python3 main.py                  # uses the default audio output
    python3 main.py --device USB     # pick the output whose name contains "USB"
    python3 main.py --list-devices   # show audio outputs and quit

Controls (until the copper ring is built):
  green button    play / resume
  red button      stop
  NeoSlider       tempo (middle = original speed; LEDs: green = 100%,
                  orange = faster, blue = slower)
  encoder turn    VOL mode: volume. Starts at 50%; clockwise = louder. One full turn
                  covers 0% -> 100%, so half a turn either way from startup hits 0% or 100%.
                  JOG mode: acts like your hand on the record (scratch)
  encoder press   switch between VOL and JOG
  FX button 1     next track (loops through everything in tracks/; keeps playing if it was)
  FX button 2     air horn (effects/Airhorn.mp3)
  disc touch pads stop (hold), scratch, beat roll, rewind -- see pads.py

PiTFT shows the current track, a scrolling waveform, and the next track's BPM/key.
Stop the class info screen first: sudo systemctl stop piscreen.service
(--no-screen runs without the PiTFT.)

Music: put .wav/.flac/.mp3 files in tracks/. Optional tracks/tracks.json:
  {"song.wav": {"bpm": 124, "key": "8A"}}
With no files, a built-in 120 BPM demo beat plays.
"""
import argparse
import json
import time
from collections import deque
from pathlib import Path

import sounddevice as sd

import hardware as hw
from audio_engine import Deck, demo_track, air_horn
from terminal_ui import Panel

HERE = Path(__file__).parent
TRACKS_DIR = HERE / "tracks"
AIRHORN_FILE = HERE / "effects" / "Airhorn.mp3"
AUDIO_EXTS = {".wav", ".flac", ".mp3", ".ogg"}

TEMPO_RANGE = 0.25            # slider ends = -25% / +25% speed
TEMPO_CENTER_ZONE = 0.04      # slider within this of the middle = exactly 100%
VOLUME_CLICKS_PER_TURN = 24   # encoder clicks in one full turn = 0% -> 100%
START_VOLUME = 0.5            # volume when the deck starts
JOG_CLICKS_PER_SEC = 15       # turning this fast = normal record speed
JOG_WINDOW = 0.08             # seconds of encoder history used to measure speed
JOG_RELEASE = 0.15            # no clicks for this long = hand lifted, record spins normally
OLED_EVERY = 0.1              # seconds between OLED redraws
TERMINAL_EVERY = 0.08         # seconds between terminal panel redraws (spinning disc frame rate)
EFFECT_MIN_SHOW = 0.5         # a quick button tap still shows its word on the OLED this long
VOLUME_SHOW = 1.0             # OLED shows "VOL xx%" this long after the last volume change


def load_playlist():
    meta = {}
    meta_file = TRACKS_DIR / "tracks.json"
    if meta_file.exists():
        meta = json.loads(meta_file.read_text())
    files = sorted(p for p in TRACKS_DIR.glob("*") if p.suffix.lower() in AUDIO_EXTS) if TRACKS_DIR.exists() else []
    return [{"path": p, "name": p.stem, **meta.get(p.name, {})} for p in files]


def slider_to_tempo(pos):
    """Slider position (0-1) -> tempo, with a dead zone in the middle that snaps to 1.0."""
    off = pos - 0.5
    if abs(off) < TEMPO_CENTER_ZONE:
        return 1.0
    amount = (abs(off) - TEMPO_CENTER_ZONE) / (0.5 - TEMPO_CENTER_ZONE)
    tempo = 1.0 + (amount if off > 0 else -amount) * TEMPO_RANGE
    return round(tempo, 2)  # whole percents, so slider noise doesn't flicker the BPM


def tempo_color(tempo):
    if tempo > 1.0:
        return (255, 140, 0)   # faster: orange
    if tempo < 1.0:
        return (0, 140, 255)   # slower: blue
    return (0, 255, 80)        # original speed: green


def optional_button(name):
    """Effect buttons are optional: the deck still runs if one is unplugged."""
    try:
        return hw.Button(hw.ADDR[name])
    except Exception:
        print(f"Note: {name} button not found at {hex(hw.ADDR[name])}; skipping it.")
        return None


def find_device(name):
    if name is None:
        return None
    for i, d in enumerate(sd.query_devices()):
        if name.lower() in d["name"].lower() and d["max_output_channels"] > 0:
            return i
    raise SystemExit(f"No audio output matching '{name}'. Try --list-devices.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", help="part of the audio output's name, e.g. USB")
    ap.add_argument("--list-devices", action="store_true")
    ap.add_argument("--oled-height", type=int, default=32)
    ap.add_argument("--no-screen", action="store_true", help="don't use the PiTFT")
    args = ap.parse_args()
    if args.list_devices:
        print(sd.query_devices())
        return

    i2c = hw.i2c_bus()
    play_btn, stop_btn = hw.Button(hw.ADDR["play"]), hw.Button(hw.ADDR["stop"])
    fx1_btn, fx2_btn = optional_button("fx1"), optional_button("fx2")
    enc, slider = hw.Encoder(i2c), hw.Slider(i2c)
    oled = hw.Oled(i2c, height=args.oled_height)

    deck = Deck(device=find_device(args.device))
    screen = None
    if not args.no_screen:
        from display import Screen
        screen = Screen(deck)
    playlist = load_playlist()
    index = 0

    if AIRHORN_FILE.exists():
        fx2_sound = deck.load_sound(AIRHORN_FILE)
    else:  # fall back to the synthesized horn so the button still does something
        print(f"Note: {AIRHORN_FILE.name} not found; using the built-in air horn.")
        fx2_sound = deck.prepare_sound(air_horn(deck.out_rate), deck.out_rate)


    pads = None
    try:
        from pads import TouchPads
        pads = TouchPads(i2c, deck)
    except Exception as e:
        print(f"Note: touch sensor not found ({e}); running without the disc pads.")

    def load(i):
        if playlist:
            t = playlist[i % len(playlist)]
            deck.load_file(t["path"])
            nxt = playlist[(i + 1) % len(playlist)] if len(playlist) > 1 else None
        else:
            data, sr = demo_track()
            deck.load(data, sr)
            t, nxt = {"name": "demo beat", "bpm": 120}, None
        if screen:
            screen.set_track(t, nxt, deck.track, deck.samplerate)
        return t

    track = load(index)
    print(f"Loaded: {track['name']}  ({len(playlist) or 'no'} tracks in tracks/)")

    mode = "VOL"
    vol_clicks = round(START_VOLUME * VOLUME_CLICKS_PER_TURN)   # 0 = silent, 24 = full
    deck.volume = vol_clicks / VOLUME_CLICKS_PER_TURN
    if screen:
        screen.start()
    jog = deque()          # (time, clicks) from recent encoder turns
    last_jog = 0.0
    last_oled = 0.0
    flash, flash_until = "", 0.0   # word shown on the OLED after a quick FX tap
    last_vol_change = -99.0
    oled_was = None
    panel = Panel()
    last_panel = 0.0

    try:
        while True:
            now = time.monotonic()

            if play_btn.was_pressed():
                deck.play()
            if stop_btn.was_pressed():
                deck.stop()
            if fx1_btn and fx1_btn.was_pressed() and len(playlist) > 1:
                oled.big("SKIP")                      # show it right away: loading takes a moment
                index = (index + 1) % len(playlist)   # after the last track, back to the first
                track = load(index)                   # keeps playing if it was playing
                flash, flash_until = "SKIP", time.monotonic() + EFFECT_MIN_SHOW
            if fx2_btn and fx2_btn.was_pressed():
                deck.trigger(fx2_sound)
                flash, flash_until = "HORN", now + EFFECT_MIN_SHOW
            if enc.was_pressed():
                mode = "JOG" if mode == "VOL" else "VOL"
                deck.platter = 1.0
                jog.clear()

            clicks = enc.delta()
            platter = 1.0
            if mode == "VOL":
                if clicks:
                    # clockwise = louder; clamped so turning back always lowers it right away
                    vol_clicks = min(VOLUME_CLICKS_PER_TURN, max(0, vol_clicks + clicks))
                    deck.volume = vol_clicks / VOLUME_CLICKS_PER_TURN
                    last_vol_change = now
            else:
                if clicks:
                    jog.append((now, clicks))
                    last_jog = now
                while jog and now - jog[0][0] > JOG_WINDOW:
                    jog.popleft()
                if now - last_jog <= JOG_RELEASE:   # otherwise hand off: record spins normally
                    speed = sum(c for _, c in jog) / JOG_WINDOW
                    platter = speed / JOG_CLICKS_PER_SEC   # 0 = held, <0 = backwards

            pad_tag = ""
            if pads:
                pad_platter, pad_tag = pads.update(now, track.get("bpm"))
                if pad_platter is not None:
                    platter = pad_platter
            deck.platter = platter

            pos = slider.value()
            deck.tempo = slider_to_tempo(pos)
            slider.show_level(pos, tempo_color(deck.tempo))
            vol = deck.volume
            tags = (f"{pad_tag}  " if pad_tag else "") + ("LOOP  " if deck.loop and pad_tag != "ROLL" else "") \
                + ("JOG  " if mode == "JOG" else "")
            if screen:
                screen.set_mode(f"{tags}VOL {vol:.0%}")

            if deck.finished and playlist:
                index = (index + 1) % len(playlist)
                track = load(index)
                deck.play()

            play_btn.led(deck.playing)
            stop_btn.led(not deck.playing)
            if fx1_btn:
                fx1_btn.led(fx1_btn.held)
            if fx2_btn:
                fx2_btn.led(fx2_btn.held)

            # OLED: the active effect in big letters while it's held, otherwise the BPM.
            if fx1_btn and fx1_btn.held:
                effect = "SKIP"
            elif fx2_btn and fx2_btn.held:
                effect = "HORN"
            elif now < flash_until:
                effect = flash
            else:
                effect = ""
            button_fx = effect
            effect = pad_tag or effect or (f"VOL {vol:.0%}" if now - last_vol_change < VOLUME_SHOW else "")
            what = effect or "BPM"
            if what != oled_was or now - last_oled > OLED_EVERY:   # redraw at once when it changes
                if effect:
                    oled.big(effect)
                else:
                    bpm = track.get("bpm")
                    big = f"{bpm * deck.tempo:.1f} BPM" if bpm else f"{deck.tempo:.0%}"
                    oled.big(big)   # just the BPM, filling the screen
                oled_was, last_oled = what, now

            # Terminal panel: track names, spinning disc, and the live readings.
            if now - last_panel > TERMINAL_EVERY:
                next_name = playlist[(index + 1) % len(playlist)]["name"] if len(playlist) > 1 else "none"
                bpm = track.get("bpm")
                fx = [f for f in (pad_tag or button_fx, "LOOP" if deck.loop and pad_tag != "ROLL" else "",
                                  "JOG" if mode == "JOG" else "") if f]
                panel.draw(track["name"], next_name, deck.seconds(), vol,
                           f"{bpm * deck.tempo:.1f}" if bpm else f"? (tempo {deck.tempo:.0%})",
                           deck.platter, ", ".join(fx))
                last_panel = now

            time.sleep(0.005)
    except KeyboardInterrupt:
        pass
    finally:
        panel.close()
        if screen:
            screen.stop()
        deck.close()
        for b in (play_btn, stop_btn, fx1_btn, fx2_btn):
            if b:
                b.led(False)
        slider.off()
        oled.clear()


if __name__ == "__main__":
    main()
