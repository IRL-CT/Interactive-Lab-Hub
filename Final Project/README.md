# The Era Phonograph
 
**Yangchen Jin (yj645)**
 
Slide the tuner and travel through New York's history. Between eras you hear radio static. When you land on an era, a sound from that time fades in, and the little screen shows the year, like the frequency on an old radio.
 
**Help and influences:** My SATOR SQUARE project from Lab 3. Feedback from Prof. Ju on my first concept and at the functional check. Claude (AI) helped with debugging, the code, the laser-cut files, and organizing this README.
 
---
 
## 1. Project Plan
 
### Big Idea
A radio-style device that lets people "tune in" to different eras of New York. Most people know a bit of the city's history, but reading about it doesn't give you a feeling of being there. Hearing the music, voices, and news of a time can do that in a few seconds. Most people at the showcase live in New York, so hearing their own city in another era makes it personal.
 
### Timeline
| Date | Goal | What happened |
|---|---|---|
| Nov 9 | First concept submitted (photos + events + narration) | done |
| Nov 11 | Feedback | changed to an audio-first radio |
| Nov 24 | Core loop: dial → static → clip | working with 1905 and 1917 |
| Nov 30 | Functional check | feedback: add pause, knob = volume, use a slider to tune |
| Dec 2–5 | Laser cut the enclosure | practice box took 3 boards (focus problem), real box cut on the first try |
| Dec 5 | Slider + ADS1115 wired, 10 eras, enclosure assembled | done |
| Dec 7 | User testing | Yan Shen: sound too quiet → turned the volume up |
| Dec 7 | Showcase | Tested by **Albert** |
 
### Parts
- Raspberry Pi 5
- Mini PiTFT 1.14" 240×135 (shows the year, its two buttons are pause)
- Adafruit I2C rotary encoder (volume)
- Slide potentiometer module (HW-233) for tuning
- ADS1115 analog-to-digital converter (the Pi has no analog input, so the slider goes through this)
- Breadboard, jumper wires, Qwiic cables (Qwiic-to-jumper for the ADS1115)
- USB speaker (the Pi 5 has no headphone jack)
- Laser-cut cardboard enclosure
 
### Fall-back Plan
- If no slider is found, the knob tunes instead and the PiTFT buttons change the volume. The code checks this when it starts.
- If the encoder is not detected, the PiTFT buttons still work.
- If smooth fading is too hard, jump between eras with a short burst of static.
- If there is no good recording for an era, I skip that era. The program only uses the clips it finds.
 
---
 
## 2. Design Process: How the Idea Evolved

### How I iterated
Every version followed the same loop:

1. **Build the smallest thing that works** (a sketch, a script, a cardboard box).
2. **Put it in front of someone**: the professor, the functional check, or just putting it in the box and using it myself.
3. **Write down what went wrong**, and what people did that I didn't expect.
4. **Change one or two things**, not everything, then go back to step 1.

The feedback came from four places: concept feedback (v2 → v3), the functional check (v3 → v4), building the enclosure (v4 → v5), and user testing (v5).

### Overview
| Version | Date | What it was | What made me change it | What changed |
|---|---|---|---|---|
| v0 | early Nov | A "time machine" chatbot for any year | Too broad, nothing physical | Narrowed to New York |
| v1 | early Nov | NYC time machine, list of outputs | Conversation too slow on a Pi | Dropped the AI conversation |
| v2 | Nov 9 | Pick a year → photo + event + old radio voice | Professor: "Does it need the photo?" | Audio only, tune through time |
| v3 | Nov 24 | The Era Phonograph: knob tunes, static between eras | Functional check: no pause, knob should be volume, use a slider | Slider tunes, knob = volume, press = pause |
| v4 | Dec 5 | Slide pot + ADS1115, 10 eras | Putting it in the box: knob press too hard, buttons covered, slot too short | Pause on screen button, extra opening, slider calibration |
| v5 | Dec 5–7 | Final enclosure with NYC stickers | User test: the sound was too quiet | Turned the volume up |

<img width="1800" height="660" alt="idea evolution" src="https://github.com/user-attachments/assets/c96dfa6f-383d-4fd5-8e08-525e1fbf0716" />

---

### v0: "Something about time"
My SATOR SQUARE project in Lab 3 sparked my interest in time. My first thought was a general "time machine" you could ask about any year. Honestly, at this stage it was a generative AI chatbot with a costume on.

**Problem:** too broad. Any year, any place, and nothing that makes it feel physical.
**Decision:** narrow it to one place.

---

### v1: NYC Time Machine
I narrowed it to New York because everyone at the showcase knows the city. I listed what you could "get back" from a year:

- a postcard written from that year
- an old radio broadcast
- street sounds of the time
- old photos
- a conversation with someone from that year

**Problem:** speech-to-text, a language model, and text-to-speech in a row would be too slow on a Pi, and people would get bored waiting.
**Decision:** drop the conversation. Keep things that are instant: photos, sound, text.

---

### v2: Photo + Event + Old Radio Voice (submitted Nov 9)
Turn a knob to pick a year, press "Go", see a real public-domain photo and the biggest event of that year, and hear an old-radio voice read it.

I already knew one risk: in Lab 5, Qwen made up almost every fact about Roosevelt Island. A history machine that gets history wrong in front of New Yorkers is bad. So I planned "fact cards" I write myself, and the AI would only rewrite them in old newspaper style.

I also thought about a thermal printer that prints a "time travel ticket", but I don't have one, so it became a stretch goal (or a QR code).

**Feedback from Professor (Nov 11):** *"Does it need the photo? Maybe you just surf back and forward in time, and you hear clips from different eras."*

---

### v3: The Era Phonograph (Nov 11 – Nov 30)
At first the feedback felt like a downgrade, but I agree now:
- Picking a year and looking at a photo is like flipping through an album. **Tuning** through time, with static in between, makes the search itself the experience.
- Sound leaves room for imagination. People fill in the picture themselves.
- No big screen means fewer parts that can break, and more time for the enclosure.

**What I built:** no HDMI screen, no "Go" button, no AI. The rotary encoder was the tuning dial (4 clicks = one era). Static plays between eras, and the clip fades in when you land on one. The Mini PiTFT only shows the year, like the frequency on a radio. I started with two clips, 1905 and 1917, to get the loop working first.

v3 terminal look

<img width="500" alt="v3_terminal" src="https://github.com/user-attachments/assets/98c92c8c-fa4b-4078-8f5a-4cc05e80a671" />


[v3 video: tuning between 1905 and 1917](https://youtube.com/shorts/003iS6-If1g?si=5APC41wfb21OiL47)

*First working version on my desk (Nov 24): Pi, PiTFT and encoder.*

**Problems I found myself:**
- The caption ran off the small screen → the text now shrinks and wraps to fit.
- Turning back the other way made the dial "stick" → I changed how the encoder is read (by change, not by position).

**Feedback at the functional check (Nov 30):**
- There was no way to pause.
- The knob would make more sense as volume, and pressing it could pause.
- A slider would feel more like tuning an old radio (the Adafruit NeoSlider was suggested).

---

### v4: Slider to tune, knob for volume (Dec 1 – Dec 5)
I couldn't get the NeoSlider in time (not on Amazon), so I used a generic slide potentiometer. The Pi has no analog input, so I added an ADS1115 to read it over I2C. The code still supports the NeoSlider if one is plugged in.

<img width="800" alt="c083d265c68fbfffcdd2c3af1af7067d" src="https://github.com/user-attachments/assets/e32ad67f-bc17-41b6-a14e-541407a9a1c7" />

<img width="800" alt="67aa83c65cad7e672d83e4006cf7dd43" src="https://github.com/user-attachments/assets/176037fb-3241-4d6d-a288-35107aef547d" />

*The new parts: slide pot (HW-233), ADS1115, breadboard and jumper wires.*

<img width="800" alt="6d3672c1772056836720e712be51d84f" src="https://github.com/user-attachments/assets/e79f5ae8-4923-4c68-8263-4256710e1481" />

*Slider wired to the ADS1115 through the breadboard.*

I tested the slider alone first with `slider_test.py`. It went from 0.01 V to 3.30 V, so the wiring was right before I touched the main program.

**More eras:** with 6 eras the gaps were too big (nothing between 1969 and 2026). I went to 10. I took out events that felt like disasters or politics, because I want this to feel warm, and added Christmas songs since the showcase is in December.

At the same time I built the enclosure (see section 4).

---

### v5: Changes after putting it in the box (Dec 5)
Putting everything in the box showed problems I didn't see on the desk:

| Problem | What I saw | What I changed |
|---|---|---|
| Knob press needed too much force | The knob was held by tape and came loose when pressed | Pause moved to the buttons next to the screen. The knob only does volume now |
| Screen buttons covered | The window only fit the display, the buttons were behind cardboard | Cut an extra opening for the button |
| Slider slot too short | I could only reach about 2014, not 2026 | Measured the voltage at both ends of the slot, added `SLIDER_LEFT` / `SLIDER_RIGHT` in the code |
| Knob turned the wrong way | Turning right made it quieter | Flipped the direction in code |

<img width="600" alt="ebe68a5e34cef7bfcabb7d620c950a68" src="https://github.com/user-attachments/assets/e1e954d0-e4bd-40d7-9090-659672230dbe" />

<img width="600" alt="25919a624f77b3efabcc0e3e162e0f3f" src="https://github.com/user-attachments/assets/1b531caa-d232-4eb3-a490-5f4bf957db6c" />

<img width="600" alt="f35418a5d14aa25b929d512325b4f467" src="https://github.com/user-attachments/assets/6b4244b5-59d0-421a-a135-81a3b46497a7" />

<img width="600" alt="d3027c6580abc89d6174ed0ec9a12d70" src="https://github.com/user-attachments/assets/a35c2688-07bb-42a7-b368-5dc0f33a1623" />

<img width="600" alt="601eb488bf2457cd4fce29fcf6b9fddc" src="https://github.com/user-attachments/assets/8e3fb502-ad3e-4658-886e-08c6fefbf33e" />

<img width="600" alt="a15d3a019bb1c137b8a7fb555a2ea04f" src="https://github.com/user-attachments/assets/c57e08cc-78fc-46fb-a78e-e3d2b4552799" />

*The Era Phonograph in its final box.*

---

## 3. How It Works
 
1. The slider position (0 to 3.3 V) is read by the ADS1115 and turned into a position between the first and last era. The eras are spread evenly along the slider.
2. The position sets two volumes: the clip is loudest when you are on an era, and static is loudest halfway between eras.
3. When the nearest era changes, the new clip starts and fades in.
4. The PiTFT shows a rolling year between eras, a caption when tuned in, a signal bar, and "PAUSED".
5. The knob changes the overall volume. Either PiTFT button (or pressing the knob) pauses and resumes.
 
### Wiring

<img width="1520" height="924" alt="wiring_diagram" src="https://github.com/user-attachments/assets/cb85daa7-6304-4862-a24f-671eb6a2db88" />

| From | To |
|---|---|
| PiTFT Qwiic port | Rotary encoder (Qwiic in) |
| Encoder Qwiic out → red | Breadboard row A (3.3 V) |
| Encoder Qwiic out → black | Breadboard row B (GND) |
| Encoder Qwiic out → blue | ADS1115 SDA |
| Encoder Qwiic out → yellow | ADS1115 SCL |
| Breadboard row A | ADS1115 VDD, slider VCC |
| Breadboard row B | ADS1115 GND, slider GND |
| Slider OTA | ADS1115 A0 |
| USB speaker | Pi USB port |
 
- Use only one side of the slider (OTA / VCC / GND). The other side (OTB / VCC / GND) is not connected.
- ADS1115 ADDR, ALRT and A1–A3 are not connected. ADDR not connected = address 0x48.
- `i2cdetect -y 1` should show **36** (encoder) and **48** (ADS1115).
- The slider must be on 3.3 V, not 5 V.
 
### Code
- [era_phonograph.py](era_phonograph.py): main program
- [prepare_audio.py](prepare_audio.py): cuts the raw clips, makes them sound like an old radio (300–3400 Hz) and makes the static. Clips from 2000 on stay clear.
- [eras.json](eras.json): the caption, start time and length for each era
- [slider_test.py](slider_test.py): prints the slider voltage, used to check wiring and to find `SLIDER_LEFT` / `SLIDER_RIGHT`
 
### How to set it up
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install pygame adafruit-blinka adafruit-circuitpython-seesaw adafruit-circuitpython-ads1x15 adafruit-circuitpython-rgb-display pillow
sudo apt install -y ffmpeg
# put clips in raw/, named by year, e.g. raw/1924.mp3
python prepare_audio.py        # makes clips/ and static.wav
python slider_test.py          # push to both ends, put the numbers in SLIDER_LEFT / SLIDER_RIGHT
sudo systemctl stop piscreen.service
python era_phonograph.py
```
Settings at the top of `era_phonograph.py`:
- `CLEAR_ZONE` / `FADE_ZONE`: how wide the clear part and the static part are
- `REVERSE_SLIDER`: flip if sliding right goes back in time
- `SLIDER_LEFT` / `SLIDER_RIGHT`: voltage at the two ends of the slot
 
### Sound clips
This is a non-commercial class project made for learning. Some clips are public domain (recordings from 1925 or earlier, or U.S. government recordings). Others are copyrighted recordings, used here only for educational demonstration. All rights belong to their owners. If you are a rights holder and want a clip removed, please open an issue and I will remove it.
 
| Year | What | Source | Status |
|---|---|---|---|
| 1905 | Give My Regards to Broadway – Billy Murray | YouTube | Public domain |
| 1917 | Over There – Billy Murray | YouTube | Public domain |
| 1924 | Rhapsody in Blue – George Gershwin, Paul Whiteman Orchestra | YouTube | Public domain |
| 1928 | Make Believe (Show Boat) – Paul Whiteman, Bing Crosby | YouTube (bsgs98) | Copyrighted, educational use |
| 1939 | New York World's Fair Opened – newsreel | YouTube (British Pathé) | Copyrighted, educational use |
| 1962 | I Wish You a Merry Christmas – Bing Crosby | YouTube (Bing Crosby official) | Copyrighted, educational use |
| 1969 | Apollo 11, "One small step" | YouTube | Copyrighted, educational use |
| 1986 | Statue of Liberty centennial – Ronald Reagan | YouTube | Copyrighted, educational use |
| 1992 | Home Alone 2: Lost in New York – Somewhere in My Memory (John Williams) | YouTube | Copyrighted, educational use |
| 2026 | Subway: "Stand clear of the closing doors" | YouTube | Copyrighted, educational use |
 
---
 
## 4. Enclosure

A slim radio-style box, 200 × 140 × 80 mm outside, finger joints, made with [boxes.py](https://boxes.hackerspace-bamberg.de/ABox?language=en) (ABox) plus a custom front panel.

Front panel: speaker grille, screen window, slider slot and knob hole. Back: two cable openings and vent slots. Sides: one round hole each.

The first design also had engraved text ("THE ERA PHONOGRAPH", 1905 / 2026). The text did not come out right in Ruby, so I deleted all the text before the final cut and used printed NYC stickers instead (Step 5).

![enclosure layout](enclosure/era_radio_box_preview.png)
*The cut file. Red = cut, black = engrave. (The text in this preview was removed before the final cut.)*

### Step 1: Practice box (3 boards)
Before the real enclosure, I spent time learning the laser cutter by cutting a box for storing my parts. It took three boards. This is where I found out the focus was a big problem.

<img width="600" alt="eec4ce6ec611df1ad90571a93ab1e76e" src="https://github.com/user-attachments/assets/1fdd3d2f-b404-4ab1-8ce1-fa901abccd2e" />

*My practice parts box.*

<img width="600" alt="fe4005184805bab23775a61c3ee0def8" src="https://github.com/user-attachments/assets/8ee750e0-6134-4d93-b855-fcbe796f8441" />

*A practice cut: only a faint black line, even at P100 V2.5. The settings were fine, the focus was wrong.*

### Step 2: Cutting the real box (first try)
Because I had already found the focus problem, I had the focus checked before cutting. The real radio box cut through cleanly on the first try, with no marks.

<img width="600" alt="29e878e85db65ba648746dd689607488" src="https://github.com/user-attachments/assets/c40a4066-1d89-4284-a7da-61a185c1a544" />

*The Trotec cutting the radio box.*

### Step 3: Assembly

<img width="600" alt="2562557bd9eed709153bc8b759f2ca8c" src="https://github.com/user-attachments/assets/29206dbf-4cfa-474b-913b-bfb53483f4af" />

*Putting it together.*

<img width="600" alt="a15d3a019bb1c137b8a7fb555a2ea04f" src="https://github.com/user-attachments/assets/1384b33c-49cd-4840-a53a-201d2939bcc1" />

*Inside: Pi, breadboard, ADS1115, speaker.*

### Step 4: Final Function Demo at home
After the box was finished, I tested everything again at home: slide from 1905 to 2026, knob for volume, screen button for pause.

[Watch Demo](https://youtube.com/shorts/kkRFjDme0EM?si=gRWW05Gm1113MrhF)

*The finished box working at home.*

### Step 5: NYC stickers
Prof. Ju said the box should carry some New York memory. Since I removed the engraved text, I printed vintage-style NYC stickers and put them on the box: the Statue of Liberty, the Empire State Building, One WTC, the 1939 World's Fair, the moon landing, a Christmas tree, the Brooklyn Bridge, a Broadway sign, a taxi and a subway sign. Some of them match the eras in the radio (1905 Broadway, 1939 World's Fair, 1969 moon, 1992 Christmas, 2026 subway).

<img height="800" alt="617c8a65ba76415046b27cef2aa0e08a" src="https://github.com/user-attachments/assets/38ca498c-50d0-4e1e-8ec2-56959321a381" />

<img height="800" alt="e0f9b04dd22d631bab859ef5efdbdb60" src="https://github.com/user-attachments/assets/1c73c59e-89c0-4044-b025-fdefd268c306" />

<img height="800" alt="27268686c902971bb3a7142b918cbbfc" src="https://github.com/user-attachments/assets/3b89e19d-ecaf-4022-927a-d51f3c8c3f49" />

<img height="800" alt="7cc492cfbc3839b2b62d0274c326e42e" src="https://github.com/user-attachments/assets/6e804395-14be-4a2b-97aa-60fac4e8d60e" />

<img height="800" alt="aa5548ea6c594e2993cf54373926de4d" src="https://github.com/user-attachments/assets/0223167d-393e-401c-a8b4-815ad4f96981" />

<img height="800" alt="8f6d4ed3bafa5cdcb5b869156ce00cdf" src="https://github.com/user-attachments/assets/b06024d0-ecf1-43cb-b105-ae02ace5d1af" />

*The box with the stickers.*

### Files
- [enclosure/era_radio_box_4mm.svg](enclosure/era_radio_box_4mm.svg): the radio box for 4 mm cardboard (this is the one I cut)
- [enclosure/era_radio_box_3mm.svg](enclosure/era_radio_box_3mm.svg): same box for 3 mm cardboard
- [enclosure/parts_box_slim_4mm.svg](enclosure/parts_box_slim_4mm.svg) / [3mm](enclosure/parts_box_slim_3mm.svg): practice box for storing parts, 250 × 200 × 45 mm
- [enclosure/era_radio_generator.py](enclosure/era_radio_generator.py), [finalize.py](enclosure/finalize.py), [text2path.py](enclosure/text2path.py): scripts that make the radio box SVG (needs boxes.py)

In the SVGs, **red = cut**, **black = engrave / score**.

Box settings: thickness 4, burn 0.2, finger 3, space 3, lid style overthetop, outside dimensions.

### Laser cutting lessons
Things I learned the hard way:
- On the Epilog, thick lines get engraved instead of cut. They need to be hairlines.
- On the Trotec (Speedy 400), the material preset decides which color cuts. "Maker LAB Cardboard 3mm" was black = cut (P100 V2.5), red = engrave. "Maker LAB Cardboard 3mm (new)" was red = cut, black = score. Check the color list in Ruby every time.
- During the practice box, my cuts only left a faint line even at P100 V2.5. The settings were fine, it was the focus. After I learned this, the real box cut through on the first try. Ask staff to check the focus, and don't move the board until you check the cut, so you can run it again.
- The engraved text did not come out right in Ruby ("THE ERA PHONOGRAPH" ended up on the line between two panels). Instead of fixing it again, I deleted all the text from the file and used stickers. Simple is safer when you only have one board.
- Design the openings for the whole part, not just the visible part. My screen window covered the screen's buttons, and the slider slot was shorter than the slider's travel.

---

## 5. User Testing

### Test 1: Yan Shen (Dec 7)
[Video: Yan Shen testing the Era Phonograph](https://youtube.com/shorts/327ZW5NfErk?si=9UExcMziYn2Znqe-)

- **What happened:** Yan Shen tried the radio by sliding through the eras.
- **Problem:** at first the sound was too quiet, it was hard to hear the clips in the room.
- **What I changed after:** I turned the volume up before the next test.

### Test 2: Albert (Dec 7, showcase)
- **What happened:** Albert tried The Era Phonograph at the showcase.
- **Feedback:** he said everything worked, it looked cool, and he didn't see any problems.

---

## 6. Reflection

**What I like about the idea.** The Era Phonograph is "retro innovation". It is not new technology. It lets people explore a past that is already fixed, through a simple interaction. It feels like something you would find in a science museum or a memorial museum. The point is not how new it is, but how it feels to find each era yourself.

**Where it came from.** The first idea came from my SATOR SQUARE project and the movie *Tenet*, where time runs backwards. I wanted to play with the idea of time. But you can't really travel in time like in the movie. If I had built my first idea, it would just be a more personal AI chatbot, and that doesn't mean much. After the feedback and the iterations, it became a real object, like an old phonograph. I think it looks retro and feels good to use.

**What I would improve.** I would make it look older and more worn. With more time and space, I would build it like a record player with a big horn on top. That would look really cool.

**Lessons:**
- **Practice before the real cut.** Before the real enclosure, I spent time learning the laser cutter and cut three boards for a practice box. That is where I found the focus problem. Because of that, the real box cut through on the first try. I was also lucky: it was close to finals and cardboard was running out, so if that cut had failed, I don't know what I would have done. Next time I would start cutting much earlier.
- **Think of a backup part early.** I was lucky that Amazon had a similar slider and that I could get everything working together. I was worried about this step. Official Adafruit parts take 5–8 business days and $10 shipping, which is not worth it for a few small parts. So you have to think ahead and order early.
- **Test early, in the real place.** In my room the sound seemed loud enough. At the showcase, with a lot of noise, it was too quiet.
- **The core is simple.** Without the box, the device itself is not very complex. The hardest part was using non-official parts and wiring them on a breadboard.

**Where it could be used.** In the right setting, I think this is a really good way for people to explore the history of a place. It could be in a museum, not as an object behind glass, but as something visitors can play with.
