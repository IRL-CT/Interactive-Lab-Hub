# Final Project: Raspberry Jam

> A cardboard DJ turntable that lets anyone scratch, speed up, slow down, and loop music with their fingers on a copper-tape vinyl.

Members: [Neeha Ravula](https://github.com/neeharavula/Interactive-Lab-Hub/tree/Fall2026) (nr485), [Gaurav Patel](https://github.com/Gtpatel02/Interactive-Lab-Hub) (gp438), [Nishant Ray](https://github.com/Nishant-Ray/Interactive-Lab-Hub) (nr487)

**Demo video:** _link_

---

## Table of Contents
1. [Concept](#1-concept)
2. [Timeline & Parts](#2-timeline-and-parts)
3. [Design](#3-design)
4. [Technical Development](#4-technical-development)
5. [Testing & Iteration](#5-testing-and-iteration)
6. [Final Demo](#6-final-demo)
7. [Reflections](#7-reflections)
8. [Team Contributions](#8-team-contributions)

---

## 1. Concept

### The Idea
A cardboard DJ turntable that lets anyone "scratch" and manipulate music with their fingers. After pressing Play (Qwiic button), the user can drag their finger around a copper-tape ring on the vinyl disc. Clockwise or counterclockwise motion speeds up, slows down, or scratches the track, and resting a finger on the center of the platter stops it. Extra copper pads trigger actions like looping or sound effects, and a rotary encoder adjusts tempo or volume. The Pi screen shows the waveform as the song plays, plus info about the next track (key/BPM) so the user can plan transitions.

### Inspiration
_TODO: Who is this for, and why does it matter?_

### User Experience
1. **Start:** The user presses the green **Play** button and a song from the playlist starts. The screen shows the waveform and track info.
2. **Scratch / speed:** The user drags a finger around the copper-tape ring on the vinyl. Clockwise and counterclockwise motion speeds up, slows down, or scratches the track depending on direction and speed.
3. **Stop the record:** Resting a finger on the center of the platter stops playback, like holding a real record.
4. **Effects:** Tapping extra copper pads triggers a loop or plays a sound effect.
5. **Adjust:** Turning the rotary encoder changes tempo or volume.
6. **Plan the next track:** The screen shows the next song's key and BPM so the user can time a transition.
7. **End:** The red **Stop** button stops the music.

### Fall-back Plans
- **Scratching isn't responsive enough:** Switch to discrete gestures. A clockwise swipe speeds up, a counterclockwise swipe slows down, and a fast back-and-forth plays a pre-recorded scratch sample
- **Real-time audio processing on the Pi is too slow:** Pre-render a few speed versions of each track (plus scratch samples) and switch between them
- **Bluetooth audio lag is noticeable:** Use a wired/USB speaker instead
- **Minimum viable version:** Play/Stop buttons, center stop pad, effect pads that trigger sounds, and the screen showing the current track. This still delivers a playful, touch-based DJ experience we can test with users


---

## 2. Timeline and Parts

### Timeline
| Dates | Goal |
| :--- | :--- |
| Nov 9–11 | Submit concept and form team |
| Nov 16–18 | Design and storyboard. Get audio playback and key buttons working with Pi |
| Nov 19–30 | Make the ring control playback speed and scratching. Add the stop pad, effect pads, rotary encoder, and waveform display |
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
| Adafruit rotary encoder | Tempo / volume control | ✅ |
| Adafruit Mini PiTFT + micro HDMI cable | Waveform and track info display (HDMI monitor if we need a bigger screen) | ✅ |
| Qwiic SHIM + Qwiic cable kit | Connects I2C devices to the Pi | ✅ |
| Breadboard | Wiring | ✅ |
| Bluetooth speaker | Audio output | ✅ |
| USB speaker or USB audio adapter + wired speaker | Backup if Bluetooth latency is too noticeable for scratching (the Pi 5 has no headphone jack) | ❌ |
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
| `main.py` | |

### Setup & Run Instructions
_Enough detail that you could rebuild this from scratch if you woke up with amnesia._

```bash
# install dependencies
pip install -r requirements.txt

# run
python main.py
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
| Neeha Ravula | **Audio engine:** playback, scratch/speed changes, stopping when a finger rests on the platter, loop/sound-effect pads, and rotary encoder control (tempo/volume). **Documentation:** code archive and README on GitHub. |
| Gaurav Patel | **Touch sensing:** wires the copper-tape ring and pads to the MPR121 and writes the code that turns finger movement around the ring into direction and speed. |
| Nishant Ray | **Display + turntable:** builds the PiTFT/HDMI interface (waveform, track info, next song's key/BPM) and the cardboard turntable. |
| All of us | User testing, the demo video, 3D printing, and reflections/documentation. We synced up weekly to make progress and test. |
