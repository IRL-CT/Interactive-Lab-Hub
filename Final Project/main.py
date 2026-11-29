"""Raspberry Jam: run the deck.

    python3 main.py                  # uses the default audio output
    python3 main.py --device USB     # pick the output whose name contains "USB"
    python3 main.py --list-devices   # show audio outputs and quit

Controls (until the copper ring is built):
  green button    play / resume
  red button      stop
  NeoSlider       volume
  encoder turn    TEMPO mode: tempo +/-1% per click
                  JOG mode:   acts like your hand on the record (scratch)
  encoder press   switch between TEMPO and JOG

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
from audio_engine import Deck, demo_track

HERE = Path(__file__).parent
TRACKS_DIR = HERE / "tracks"
AUDIO_EXTS = {".wav", ".flac", ".mp3", ".ogg"}

TEMPO_STEP = 0.01             # per encoder click
TEMPO_MIN, TEMPO_MAX = 0.5, 1.5
JOG_CLICKS_PER_SEC = 15       # turning this fast = normal record speed
JOG_WINDOW = 0.08             # seconds of encoder history used to measure speed
JOG_RELEASE = 0.15            # no clicks for this long = hand lifted, record spins normally
OLED_EVERY = 0.1              # seconds between OLED redraws


def load_playlist():
    meta = {}
    meta_file = TRACKS_DIR / "tracks.json"
    if meta_file.exists():
        meta = json.loads(meta_file.read_text())
    files = sorted(p for p in TRACKS_DIR.glob("*") if p.suffix.lower() in AUDIO_EXTS) if TRACKS_DIR.exists() else []
    return [{"path": p, "name": p.stem, **meta.get(p.name, {})} for p in files]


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
    enc, slider = hw.Encoder(i2c), hw.Slider(i2c)
    oled = hw.Oled(i2c, height=args.oled_height)

    deck = Deck(device=find_device(args.device))
    screen = None
    if not args.no_screen:
        from display import Screen
        screen = Screen(deck)
    playlist = load_playlist()
    index = 0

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

    mode = "TEMPO"
    if screen:
        screen.set_mode(mode)
        screen.start()
    jog = deque()          # (time, clicks) from recent encoder turns
    last_jog = 0.0
    last_oled = 0.0

    try:
        while True:
            now = time.monotonic()

            if play_btn.was_pressed():
                deck.play()
            if stop_btn.was_pressed():
                deck.stop()
            if enc.was_pressed():
                mode = "JOG" if mode == "TEMPO" else "TEMPO"
                if screen:
                    screen.set_mode(mode)
                deck.platter = 1.0
                jog.clear()

            clicks = enc.delta()
            if mode == "TEMPO":
                if clicks:
                    deck.tempo = min(TEMPO_MAX, max(TEMPO_MIN, deck.tempo + clicks * TEMPO_STEP))
            else:
                if clicks:
                    jog.append((now, clicks))
                    last_jog = now
                while jog and now - jog[0][0] > JOG_WINDOW:
                    jog.popleft()
                if now - last_jog > JOG_RELEASE:
                    deck.platter = 1.0      # hand off: record spins normally
                else:
                    speed = sum(c for _, c in jog) / JOG_WINDOW
                    deck.platter = speed / JOG_CLICKS_PER_SEC   # 0 = held, <0 = backwards

            vol = slider.value()
            deck.volume = vol
            slider.show_level(vol)

            if deck.finished and playlist:
                index += 1
                track = load(index)
                deck.play()

            play_btn.led(deck.playing)
            stop_btn.led(not deck.playing)

            if now - last_oled > OLED_EVERY:
                bpm = track.get("bpm")
                big = f"{bpm * deck.tempo:.1f} BPM" if bpm else f"{deck.tempo:.0%}"
                oled.show(big, f"{mode}  {deck.tempo - 1:+.0%}")
                last_oled = now
                print(f"{'PLAY' if deck.playing else 'STOP'}  {mode:5s}  tempo {deck.tempo:.2f}  "
                      f"platter {deck.platter:+.2f}  vol {vol:4.0%}  "
                      f"{deck.seconds():5.1f}/{deck.length():.0f}s  {track['name']}   ", end="\r")

            time.sleep(0.005)
    except KeyboardInterrupt:
        print()
    finally:
        if screen:
            screen.stop()
        deck.close()
        play_btn.led(False)
        stop_btn.led(False)
        slider.off()
        oled.clear()


if __name__ == "__main__":
    main()
