# Final Project: Raspberry Jam

> A cardboard DJ turntable that lets anyone scratch, speed up, slow down, and loop music with their fingers on a copper-tape vinyl.

Members: [Neeha Ravula](https://github.com/neeharavula/Interactive-Lab-Hub/tree/Fall2026) (nr485), [Gaurav Patel](https://github.com/Gtpatel02/Interactive-Lab-Hub) (gp438), [Nishant Ray](https://github.com/Nishant-Ray/Interactive-Lab-Hub) (nr487)

**Demo video:** _link_

---

## Table of Contents
- [Quick Start (for the team)](#quick-start-for-the-team)

1. [Concept](#1-concept)
2. [Timeline & Parts](#2-timeline-and-parts)
3. [Design](#3-design)
4. [Technical Development](#4-technical-development)
5. [Testing & Iteration](#5-testing-and-iteration)
6. [Final Demo](#6-final-demo)
7. [Reflections](#7-reflections)
8. [Team Contributions](#8-team-contributions)

---

## Quick Start (for the team)

_Status as of Nov 29:_ the deck runs end to end on the Pi with the **demo beat**: buttons, tempo, volume, scratching (with the encoder as a stand-in for the ring), BPM on the OLED, and waveform/track info on the PiTFT. **Not built yet:** copper ring, center stop pad, effect pads (all on the MPR121), real music, the cardboard deck.

### Run it
SSH into the Pi, then:
```bash
cd ~/Interactive-Lab-Hub/"Final Project"
git pull
python3 -m venv venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt     # only needed when requirements.txt changes
sudo systemctl stop piscreen.service           # frees the PiTFT (the class info screen)
python3 hw_test.py                             # every part should say OK (mpr121 MISSING until it's plugged in)
python3 main.py --device USB                   # Ctrl+C to quit
```

**Shortcut:** `./lets_jam.sh` does the venv, PiTFT and `main.py --device USB` steps in one go, from any folder. Extra options pass through, e.g. `./lets_jam.sh --no-screen`.

### Controls
| Control | What it does |
| :--- | :--- |
| Green button | Play / resume |
| Red button | Stop |
| NeoSlider | Tempo, −25% to +25%; the middle is 100% (original speed). OLED shows BPM. LEDs: green = 100%, orange = faster, blue = slower |
| Encoder turn (**VOL** mode) | Volume. Starts at **50%**; clockwise = louder, counterclockwise = quieter. One full turn covers 0% to 100%, so half a turn from where it started reaches 0% or 100%. The encoder has no fixed positions, so the code counts from wherever it points at startup (set `START_VOLUME` in `main.py` to change it) |
| Encoder press | Switch between **VOL** and **JOG** |
| FX button 1 (`0x6F`, end of the chain) | **Next track:** skips to the next song in `tracks/` (alphabetical order, back to the first after the last); keeps playing if it was playing |
| FX button 2 (`0x6C`, next to the touch sensor) | **Air horn** over the music (plays [`effects/Airhorn.mp3`](effects/); swap that file to change the sound) |
| Disc pads (MPR121) | 4 pairs of copper pads, each a button: **stop** (hold to freeze the record, let go to continue), **scratch** (hold: the record rocks back and forth until you let go), **beat roll** (hold to stutter a tiny slice of the beat), **rewind** (hold: the record spins backwards fast; let go and it plays on from there). Which electrode does what is set in `PAD_FUNCTIONS` in [`pads.py`](pads.py) |
| Encoder turn (**JOG** mode) | Acts like a hand on the record: fast turns scratch, counterclockwise plays backwards, pausing holds the record still |

**OLED:** normally shows just the BPM, filling the screen. While an effect is active it fills the screen with one word: **ROLL**, **SCRATCH**, **REWIND**, **HOLD** (disc pads), **SKIP**, **HORN** (FX buttons), or **VOL xx%** for a second after turning the volume knob. It goes back to the BPM when you let go. The words are set in `LABELS` in [`pads.py`](pads.py) and in [`main.py`](main.py). The PiTFT shows only the current song, a scrolling waveform, and the next song.

### Where your part plugs in
- **Copper ring (Gaurav):** plug the MPR121 into the end of the Qwiic chain (address `0x5A`). `hw_test.py` already prints which pads are touched. Your code should turn finger movement into one number and set **`deck.platter`**:
  - `1.0` = record spinning normally (no finger)
  - `0.0` = finger holding the record still (silent)
  - `> 1` faster forward, `< 0` backwards; e.g. `-2.0` = backwards at double speed

  JOG mode in [`main.py`](main.py) does exactly this with the encoder (look for `deck.platter`), so the ring can replace that block. The audio engine needs no changes.
- **PiTFT (Nishant):** everything on the screen is drawn in `_draw()` in [`display.py`](display.py) (layout sketch at the top of the file; colors and sizes are constants at the top). It runs in its own thread at 12 fps. Track info comes from `tracks/tracks.json`.
- **Music:** put `.mp3`/`.wav` files in [`tracks/`](tracks/) (they play in filename order, so prefix `01_`, `02_`…) and add their BPM and key to `tracks/tracks.json`:
  ```json
  {"01_funky.mp3": {"bpm": 98, "key": "A minor"}}
  ```

### Hardware setup (already done on our Pi)
- **Qwiic chain:** PiTFT Qwiic port → red button (`0x6E`) → green button (`0x6D`) → NeoSlider (`0x30`) → MPR121 touch sensor (`0x5A`) → FX button 2 (`0x6C`, air horn) → FX button 1 (`0x6F`, next track). The encoder (`0x36`) and OLED (`0x3C`) are on the chain too. Order doesn't matter electrically, but every address must be unique. ⚠️ The connector next to the Pi's USB ports labelled **FAN** looks like a Qwiic port but isn't: don't plug Qwiic cables into it.
- **USB speaker:** its own volume is set to 50% (`amixer -c 2 sset PCM 50%` then `sudo alsactl store`); the encoder controls volume below that.

### Troubleshooting
| Problem | Fix |
| :--- | :--- |
| No sound | Check the speaker volume isn't 0%: `amixer -c 2`. If the card number changed, `aplay -l` shows it. Test with `speaker-test -D plughw:2,0 -c 2 -t sine -l 1`. |
| `No audio output matching 'USB'` | Run `python3 main.py --list-devices` and use part of the speaker's name. |
| A button doesn't respond but `hw_test` says OK | Two buttons probably share an address (every Qwiic button ships as `0x6F`). Unplug all but the new one and run `python3 set_button_address.py 0x6B` (any free address), then add it to `ADDR` in `hardware.py`. |
| `Seesaw hardware ID returned 0xff` | Startup glitch on the slider/encoder; run again. If it keeps happening, check the Qwiic cables. |
| PiTFT flickers or shows the IP screen | `sudo systemctl stop piscreen.service` |
| `ModuleNotFoundError` | Activate `.venv` first, then `python3 -m pip install -r requirements.txt` |
| Need to run without the PiTFT | `python3 main.py --device USB --no-screen` |

---

## 1. Concept

### The Idea
A cardboard DJ turntable that lets anyone "scratch" and manipulate music with their fingers. After pressing Play (Qwiic button), the user can drag their finger around a copper-tape ring on the vinyl disc. Clockwise or counterclockwise motion speeds up, slows down, or scratches the track, and resting a finger on the center of the platter stops it. Extra copper pads trigger actions like looping or sound effects, a NeoSlider fader adjusts tempo, and a rotary encoder controls volume. The Mini PiTFT shows the current song, its waveform as it plays, and the next song coming up, and a small Qwiic OLED shows the current BPM.

### Inspiration
_TODO: Who is this for, and why does it matter?_

### User Experience
1. **Start:** The user presses the green **Play** button and a song from the playlist starts. The PiTFT shows the waveform and track info, and the OLED shows the BPM.
2. **Scratch / speed:** The user drags a finger around the copper-tape ring on the vinyl. Clockwise and counterclockwise motion speeds up, slows down, or scratches the track depending on direction and speed.
3. **Stop the record:** Resting a finger on the center of the platter stops playback, like holding a real record.
4. **Effects:** Tapping extra copper pads triggers a loop or plays a sound effect.
5. **Adjust:** Sliding the NeoSlider fader changes tempo (the OLED updates the BPM, and the fader's LEDs show faster/slower), and turning the rotary encoder changes volume.
6. **Plan the next track:** The PiTFT shows which song is coming up next.
7. **End:** The red **Stop** button stops the music.

### Fall-back Plans
- **Scratching isn't responsive enough:** Switch to discrete gestures. A clockwise swipe speeds up, a counterclockwise swipe slows down, and a fast back-and-forth plays a pre-recorded scratch sample
- **Real-time audio processing on the Pi is too slow:** Pre-render a few speed versions of each track (plus scratch samples) and switch between them
- **Copper ring doesn't work for touch:** Use an Adafruit APDS9960 gesture sensor instead (e.g. swipe to speed up/slow down, hand distance for effects)
- **Minimum viable version:** Play/Stop buttons, center stop pad, effect pads that trigger sounds, and the screen showing the current track. This still delivers a playful, touch-based DJ experience we can test with users


---

## 2. Timeline and Parts

### Timeline
| Dates | Goal |
| :--- | :--- |
| Nov 9–11 | Submit concept and form team |
| Nov 16–18 | Design and storyboard. Get audio playback and key buttons working with Pi |
| Nov 19–30 | Make the ring control playback speed and scratching. Add the stop pad, effect pads, rotary encoder, NeoSlider, and waveform display |
| Week of Dec 1 | Functional check-off. Print out turntable deck, discs, and additional buttons. Test and iterate. |
| Dec 7 | Presentation and demo |
| Dec 14 | Write-up and documentation due |

### Parts
| Part | Purpose | Have it? |
| :--- | :--- | :--- |
| Raspberry Pi 5 + power supply + microSD | Runs touch sensing, audio, and display | ✅ |
| Adafruit MPR121 capacitive touch sensor | Reads the copper-tape ring and pads | ✅ |
| Copper foil tape + alligator clips | Touch ring, center stop pad, and effect pads | ✅ (need extra tape) |
| SparkFun Qwiic buttons (green, red) | Play / Stop | ✅ |
| 2 more SparkFun Qwiic buttons | Effects: loop and air horn | ✅ |
| Adafruit rotary encoder + soft rubber knob | Volume control | ✅ |
| Adafruit NeoSlider (I2C, `0x30`) | Tempo fader; LEDs show faster/slower | ✅ |
| Adafruit Mini PiTFT + micro HDMI cable | Waveform and track info display (HDMI monitor if we need a bigger screen) | ✅ |
| SparkFun Qwiic OLED (I2C, `0x3C`) | Shows the current BPM | ✅ |
| Qwiic SHIM + Qwiic cable kit | Connects I2C devices to the Pi | ✅ |
| Breadboard | Wiring | ✅ |
| USB speaker | Audio output (the Pi 5 has no headphone jack; USB avoids Bluetooth lag when scratching) | ✅ |
| Bluetooth speaker | Backup audio output | ✅ |
| Adafruit APDS9960 gesture sensor | Backup input if the copper ring doesn't work | ✅ |
| Cardboard | Turntable enclosure and vinyl disc | ❌ |
| Royalty-free/local audio tracks | Playlist | ❌ |

---

## 3. Design

_Sketches, storyboards, photos, and videos showing how the idea evolved. What changed and why?_

### Storyboard
<!-- ![storyboard](images/storyboard.jpg) -->

### Prototypes
<!-- ![prototype v1](images/prototype_v1.jpg) -->

---

## 4. Technical Development

### System Architecture
_Diagram of how the pieces connect (sensors → Pi → outputs / network / models)._

<!-- ![architecture](images/architecture.png) -->

### Software & Code
| File | Description |
| :--- | :--- |
| [`lets_jam.sh`](lets_jam.sh) | One-command start: turns on the venv, frees the PiTFT, runs `main.py --device USB` |
| [`main.py`](main.py) | Runs the deck: connects the buttons, encoder, NeoSlider, OLED, and PiTFT to the audio engine |
| [`pads.py`](pads.py) | Disc touch pads (MPR121): stop, scratch, beat roll, and rewind |
| [`display.py`](display.py) | PiTFT screen: current song, scrolling waveform, and the next song |
| [`terminal_ui.py`](terminal_ui.py) | Live terminal panel: current/next song, a spinning ASCII record, and volume, BPM, platter, and FX |
| [`audio_engine.py`](audio_engine.py) | Virtual record deck: variable-speed, reverse (scratch), and stop playback, plus a built-in demo beat |
| [`hardware.py`](hardware.py) | I2C addresses and wrappers for each Qwiic part |
| [`hw_test.py`](hw_test.py) | Checks every part on the I2C bus and shows live readings |
| [`set_button_address.py`](set_button_address.py) | Changes a Qwiic button's I2C address (needed for every button after the first) |
| [`requirements.txt`](requirements.txt) | Python libraries |
| `tracks/` | Music files (`.wav`/`.flac`/`.mp3`) and optional `tracks.json` with each track's BPM/key |

### Setup & Run Instructions
_Enough detail that you could rebuild this from scratch if you woke up with amnesia._

**Qwiic chain:** PiTFT Qwiic port → red Stop button (`0x6E`) → green Play button (`0x6D`) → NeoSlider (`0x30`) → MPR121 touch sensor (`0x5A`) → FX button 2 (`0x6C`, air horn) → FX button 1 (`0x6F`, next track), plus the rotary encoder (`0x36`) and OLED (`0x3C`). Every Qwiic button ships as `0x6F`, so all but the last FX button had their address changed with [`set_button_address.py`](set_button_address.py), each while it was the only `0x6F` button on the bus (unplug the buttons further down the chain first).

```bash
# system libraries for audio
sudo apt install -y libportaudio2 libsndfile1

# Python libraries (inside the project's .venv)
python3 -m pip install -r requirements.txt

# check every part is connected
python3 hw_test.py

# run the deck (--device USB picks the USB speaker; --list-devices shows outputs)
python3 main.py --device USB
```

---

## 5. Testing and Iteration

### Test Plan
_Who will you test with, what tasks will they do, and what are you trying to learn?_

### Test Sessions
| Participant | Date | Observations | Key Feedback |
| :--- | :--- | :--- | :--- |
| P1 | | | |
| P2 | | | |

### Changes Made
_What did you revise in code, hardware, or design after testing, and why?_

---

## 6. Final Demo

_Photos and video of the finished device, plus a description of what it can do._

<!-- ![final device](images/final.jpg) -->

**Video of people using it:** _link_

---

## 7. Reflections

_What did you learn? What would you do differently? What do you wish you knew at the start?_

---

## 8. Team Contributions

| Member | Contributions |
| :--- | :--- |
| Neeha Ravula | **Audio engine:** playback, scratch/speed changes, stopping when a finger rests on the platter, loop/sound-effect pads, and NeoSlider (tempo) and rotary encoder (volume) controls. **Documentation:** code archive and README on GitHub. |
| Gaurav Patel | **Touch sensing:** wires the copper-tape ring and pads to the MPR121 and writes the code that turns finger movement around the ring into direction and speed. |
| Nishant Ray | **Display + turntable:** builds the PiTFT/HDMI interface (waveform, track info, next song's key/BPM) and the cardboard turntable. |
| All of us | User testing, the demo video, 3D printing, and reflections/documentation. We synced up weekly to make progress and test. |
