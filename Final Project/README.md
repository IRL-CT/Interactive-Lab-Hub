# Fridge Watch

A Raspberry Pi with a webcam that watches the items in a fridge shared by roommates and alerts each person when something of theirs may be expiring.

## Concept and plan

**Original concept (submitted Nov 9):**

> My concept is a pi that watches the items in the fridge for all the roommates and helps alert when things may be expiring.

The plan below was written up afterwards, on Dec 7, from how the project was actually built. It wasn't part of the Nov 9 submission.

**Timeline**

| Date | Milestone |
|---|---|
| Nov 9 | Concept submitted |
| Nov 11 – 18 | Team formation and working sessions |
| Week of Dec 1 | Functional check-off <!-- TODO (Aryan): did the check-off happen, and what was shown? --> |
| Dec 7 | Webcam version built and tested on the Pi, first real test, demo video, in-class presentation |
| Dec 14 | Write-up and documentation due |

**Parts**

| Part | Used for |
|---|---|
| Raspberry Pi 5 Model B (Raspberry Pi OS, Debian 12 bookworm) | runs `fridge_watch.py`: camera, YOLO, MediaPipe, MQTT |
| USB 1080p webcam (generic, USB ID `32e6:9221`) | sees the items and the finger counts |
| Laptop | runs `fridge_board.py`: fridge contents and alert notifications |
| Wi-Fi (a phone hotspot during testing) and the class MQTT broker `farlab.infosci.cornell.edu` | carries the alerts from the Pi to the laptop |

**Core technical loop** (what has to work for the project to work at all): an item is held up and recognized, a roommate claims it, and that roommate is alerted before it expires.

**Fallback plans**

- *YOLO doesn't recognize the item* (it only knows about a dozen foods, and has no class for potatoes or milk cartons): the roommate picks the item from a short list or types its name instead. Not built yet.
- *Finger counting is unreliable:* use one touch pad per roommate (the MPR121 from Lab 6) or a keypad to claim items.
- *The broker or Wi-Fi is down:* alerts still print on the Pi, and the item list is saved in `items.json` (already built).

## Demo video

[![Fridge Watch demo](https://img.youtube.com/vi/s6J65SfIj9k/0.jpg)](https://youtu.be/s6J65SfIj9k)

https://youtu.be/s6J65SfIj9k

## Setup

![Fridge Watch setup: Pi and webcam on the kitchen counter next to the fridge](imgs/setup.jpg)

The Pi and webcam sit on the counter next to the fridge. A laptop runs the board that shows the fridge's contents and pops up alerts.

![What the Pi's camera sees, with the status bar drawn by fridge_watch.py](imgs/camera_view.jpg)

The Pi's camera view as served by `--web`. The status bar at the top tells the user what to do next ("Hold an item up to the camera", "banana: show fingers", "Done! Take the item away").

## How it works

Everything happens in front of the webcam:

1. **Hold a food item up to the camera.** YOLO (`yolo26n`, COCO classes) names it: banana, apple, orange, broccoli, carrot, sandwich, hot dog, pizza, donut, cake, bottle, cup or bowl.
2. **Hold up fingers to say whose it is.** MediaPipe Hands counts fingers:
   - 1–4 fingers: roommate 1–4 claims the item
   - open palm (5): the item is used up, so the oldest one of that kind is removed
3. Each item gets a shelf life by type. When one has a day or less left, and again once it has probably gone off, an alert is published over MQTT and the laptop board shows a notification for that roommate.

The finger count uses the hand showing the most fingers, so the hand still curled around the item doesn't count as a claim. A reading has to hold steady for about a second before it counts.

| Topic (broker `farlab.infosci.cornell.edu`) | Payload |
|---|---|
| `IDD/fridgewatch/alert` | `{"owner", "item", "days_left", "msg", "t"}` |
| `IDD/fridgewatch/event` | `{"msg", "t"}`: added / removed / ignored |
| `IDD/fridgewatch/inventory` (retained) | every item with its owner and days left |
| `IDD/fridgewatch/online` (retained) | `1` / `0` (last will) |

## Files

- `fridge_watch.py`: runs on the Pi. Camera, YOLO, finger counting, the item list (`items.json`), expiry checks and MQTT.
- `fridge_board.py`: runs on a laptop. Shows the fridge, the events and the alerts, with macOS notifications (`--speak` reads alerts aloud).
- `imgs/`: photos.

## Running it

On the Pi, using the Lab 5 venv, which has `ultralytics`, `mediapipe`, `opencv` and `paho-mqtt<2`:

```bash
cd ~/Interactive-Lab-Hub/"Final Project"
../"Lab 5"/.venv/bin/python fridge_watch.py --names Aryan,Sam,Jo --web
```

- `--web`: streams the annotated camera view at `http://<pi-ip>:8000`. If Chrome on macOS can't reach the Pi's IP (Local Network permission), tunnel it with `ssh -N -L 8000:localhost:8000 pi@<pi-ip>` and open `http://localhost:8000`.
- `--day-seconds 20`: makes a "day" pass in 20 s, so alerts show up within minutes during testing.
- `--show`: opens an OpenCV window instead, if the Pi has a display.
- `--reset`: empties the fridge.
- `--fake`: no camera; type `item banana`, `fingers 2`, `palm` or `list` to test the logic.
- `--preview`: camera stream only, for aiming the camera.

On the laptop:

```bash
pip install "paho-mqtt<2"
python fridge_board.py --me Aryan      # notifications for my items only
```

The YOLO model is `Lab 5/yolo26n_ncnn_model`. On a Pi it runs at about 9–10 fps together with MediaPipe.

## First real test (2026-12-07)

A run with three roommates and `--day-seconds 20`, from the Pi's log:

- Recognized and claimed: banana, donut and bottle, for all three roommates. The cup was recognized twice but timed out with no claim.
- Alerts fired on schedule, once per item, first "expires within a day" and then "gone off".
- The finger count is jumpy. While one item was being claimed, the reading went 4, 2, 3, 5, 1, 5, 4, 2, 3 within about 2 s before it settled.

Frames from the demo video: the laptop board is on the left, the Pi's camera view on the right.

| Item recognized | Claiming it with fingers | A sauce bottle recognized as "bottle" |
|---|---|---|
| ![banana recognized](imgs/test_banana_seen.jpg) | ![hand tracking while claiming the banana](imgs/test_banana_fingers.jpg) | ![sauce bottle recognized](imgs/test_bottle_seen.jpg) |

- **0:04:** YOLO boxes the banana ("I see: banana..."). The board on the left has just shown "your banana expires within a day" and then "has probably gone off" for an earlier banana.
- **0:06:** MediaPipe tracks both hands while the banana is being claimed. The hand still holding the banana counts as a hand too, which is part of why the finger count jumps.
- **0:16:** a hot sauce bottle is recognized as the generic COCO class "bottle", so it gets the 7-day bottle shelf life. That's too short for a sauce; the storyboard has sauces with no expiry.

## Concept sketches

![Hand-drawn storyboard: adding new items, recognizing a roommate, alerting about old food](imgs/storyboard.jpg)

Storyboard of the three interactions:

- **Adding new items:** holding a banana up to the camera logs "Aryan: 1 banana, expires ~5 days". Holding up a ketchup bottle logs "Aryan: 1 ketchup bottle, no expiry".
- **Recognizing a roommate:** the device asks you to "hold a number up to recognize you". Holding up one finger gets "Welcome, Aryan".
- **Alerting about old food:** the device tells you "Your bananas are expiring in 2 days".

## User testing

<!-- TODO (Aryan): who tested it, what you asked them to do, what happened, what you changed -->

## Reflection

<!-- TODO (Aryan): what you learned / wish you knew at the start -->

## Team

<!-- TODO (Aryan): team members and who did what -->
