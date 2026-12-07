# Fridge Watch

A Raspberry Pi with a webcam that watches the items in a fridge shared by roommates and alerts each person when something of theirs may be expiring.

## Demo video

[![Fridge Watch demo](https://img.youtube.com/vi/s6J65SfIj9k/0.jpg)](https://youtu.be/s6J65SfIj9k)

https://youtu.be/s6J65SfIj9k

## Setup

![Fridge Watch setup: Pi and webcam on the kitchen counter next to the fridge](imgs/setup.jpg)

The Pi and webcam sit on the counter next to the fridge. A laptop runs the board that shows the fridge's contents and pops up alerts.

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
