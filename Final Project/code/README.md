# Linked mailboxes

Two Raspberry Pi mailboxes. The sending box photographs a handwritten card and
sends it over the network; the receiving box prints it on a WalkPrint-type mini
thermal printer, without the WalkPrint app.

```
Sending box    card lands -> detector confirms it -> 2 s to settle -> photo -> clean-up -> send -> trapdoor
Receiving box  letter arrives -> print -> flag up -> "Letter collected" -> flag down
```

Each Pi runs one program, `python3 -m mailbox.box`, which also serves a
dashboard showing both boxes: the step each is on, the link between them, the
photo and the cleaned-up letter, every part's state, a log, and manual controls.

| File | Job |
|---|---|
| `mailbox/box.py` | The mailbox itself: steps, sending, receiving, dashboard API |
| `mailbox/detector.py` | The letter detector and its page (from `letter_recognition.py` in mailbox.zip) |
| `mailbox/camera.py` | The webcam stream and its exposure lock |
| `mailbox/dashboard.html` | The dashboard page |
| `mailbox/hardware.py` | Door sensor, light and servos, each simulated until configured |
| `mailbox/letter.py` | Cleans the camera photo into a black-and-white print |
| `mailbox/printer.py` | Talks to the printer over Bluetooth |
| `mailbox/config.py` | Every setting and its default |

## Try it on a laptop, no hardware

Needs OpenCV for the detector (`pip install opencv-python-headless`). From the
project folder, in two terminals:

```sh
python3 -m mailbox.box --config demo/sender.toml
python3 -m mailbox.box --config demo/receiver.toml
```

The demo sending box's "camera" is the picture `demo/view.jpg`. `python3
demo/drive.py` calibrates the empty box, drops a card in (copies
`demo/box-letter.jpg` over it), and walks the letter through to the printed
strip, the flag and "collected". Watch it on the dashboard at
<http://127.0.0.1:8870/?token=demo> and on the detector page at
<http://127.0.0.1:8872/>.

## Setup on both Pis

Raspberry Pi OS Bookworm or newer (needs Python 3.11+).

```sh
sudo apt install python3-pil python3-numpy
sudo apt install python3-opencv v4l-utils  # sending box only: the detector and the exposure lock
cp mailbox.example.toml mailbox.toml       # then edit it
python3 -m mailbox.box
```

Then open `http://<pi-address>:8765/?token=<your token>`. The page from either
box shows both.

## The camera starts each letter

With `trigger = "camera"` under `[box]`, the sending box runs the letter
detector from `letter_recognition.py` on its webcam:

1. The webcam streams at 1280x720, 30 fps, with exposure (24 ms), gain (0),
   brightness (5) and white balance locked, so the picture only changes when
   something is put in the box. If the webcam drifts back to auto, the box
   locks it again within 3 seconds.
2. Each frame is compared with the saved photo of the empty box, inside the
   selected area. Something new that stays in the same place for 3 looks in a
   row (about 0.3 s) is a letter.
3. The box waits 2 s (`camera.still`) for the card to settle and the hand to
   leave. If nothing is left by then, nothing happens.
4. The photo is the sharpest frame of the last second, flipped like the
   detector page and straightened from the card's four corners. The clean-up
   then makes the black-and-white print. A blank card is not sent and the
   trapdoor stays shut.
5. The letter is sent, then the trapdoor opens (0 to 40 deg at 5 ms a
   degree), holds 1 s and closes.
6. For the next 5 s (`detector.cooldown`) nothing new is taken, so the
   trapdoor's own movement is not a letter. A card that stays in the box is
   never sent twice; take it out and put it back to send it again.

## Calibration

The empty box is calibrated on the detector page, `http://<sending-pi>:8080/`
(the dashboard links to it). Take everything out of the box, press "select
area" and drag over the slot, then press "calibrate empty scene". Flip H or V
if writing reads backwards; the print is turned the same way. It is saved in
the state folder (`null_scene.jpg`, `null_scene.json`) and used at every start,
so you only redo it when the camera or the box moves. Until there is one, the
box does nothing by itself.

The servos go to their rest positions (trapdoor closed, flag down) whenever the
box starts. Their angles are in `mailbox.toml` and can be changed on the
dashboard with "Move to angle" and "Save this angle".

`python3 -m mailbox.detector` runs the detector page alone, for tuning, with
no sending and no servos (stop the mailbox first: only one program can open
the webcam).

## Wiring up the hardware

Every part starts out simulated and is operated from the dashboard. To make a
part real, give it a driver in `mailbox.toml` and restart the box:

| Part | Drivers | How to find its settings |
|---|---|---|
| Door | `gpio` switch, or `proximity` / `light` from a VCNL4040 | Watch "Sensor on the bus" on the dashboard with the door open and shut, and put the threshold between the two readings |
| Light | `gpio` pin, or `pca9685` channel | "Light on" on the dashboard |
| Trapdoor, flag | `pca9685` channel, or `gpio` pin | "Move to angle" on the dashboard, then "Save this angle" |

On the camera Pi's servo HAT the trapdoor is on channel 12 (closed 0, open 40)
and the flag on channel 0 (down 0, up 90). Degrees are on the SparkFun servo
HAT library's scale: 0 deg is a 1.0 ms pulse, 90 deg a 2.0 ms pulse, up to
135 deg. The flag belongs to the receiving box but is wired to the sending
box: on the receiving box set `[flag] driver = "remote"`, and it raises the
flag on the sending box after each print. "Letter collected" on the receiving
box's dashboard lowers it.

Turn "Auto mode" off on the dashboard to watch a sensor without the box
reacting to it. If a driver cannot start, the part falls back to simulated and
the dashboard shows why.

## The printer

WalkPrint sends these printers a handful of ESC/POS-style commands. Printers
that advertise as `YHK-xxxx` take them over Classic Bluetooth serial (RFCOMM);
some others (for example `YMP-01`) take the same bytes over BLE.

| Bytes | Meaning |
|---|---|
| `1B 40` | Reset |
| `1D 49 F0 nn` | Density, `nn` = 5–30 |
| `1D 76 30 00 xL xH yL yH` + data | Raster image, 384 dots (48 bytes) per row, 1 = black |
| `0A` | Feed one line |

Switch the printer on, make sure no phone is connected to it, then:

```sh
python3 -m mailbox.printer scan          # note the address of YHK-xxxx or similar
python3 -m mailbox.printer probe         # shows the channel and the printer's replies
python3 -m mailbox.printer test          # prints a test page
```

The YHK-2822 needs no pairing and answers on RFCOMM channel 2. It often ignores
the first few connection attempts ("Host is down"); the driver retries for
about 30 seconds and the box retries after that. If `probe` never connects over
RFCOMM, set `transport = "ble"` (needs `sudo apt install python3-bleak`).
`transport = "dryrun"` saves each print as a file instead.

If the printer connects but prints nothing or garbage, your unit speaks a
different dialect. Capture what WalkPrint sends: on an Android phone turn on
Developer options → "Enable Bluetooth HCI snoop log", print one image from
WalkPrint, pull the log with `adb bugreport`, and open `btsnoop_hci.log` in
Wireshark.

## The camera and the clean-up

```sh
python3 -m mailbox.letter photo.jpg out.png     # preview the clean-up on a saved photo
```

The clean-up straightens and crops the card (with the camera trigger the
detector has already straightened it), works out which way the writing reads,
evens out the lighting, and prints ink solid and shaded areas as dot patterns.
It stays a picture of the handwriting: there is no text recognition. A photo
with no card or no writing is not sent, and the trapdoor stays shut. Letters
that cannot be delivered wait in the outbox and are retried every minute.

For the best result: the whole card in view with darker background on all four
sides, steady light that does not change while the box runs, and a matte floor.

## Connecting two homes

`peer_url` must be reachable from the other Pi. On one network the `.local`
name works. Across the internet, install Tailscale on both Pis and use the
Tailscale names; do not forward the port on a home router.

## Start on boot

Save as `/etc/systemd/system/mailbox.service` (change the user and path), then
`sudo systemctl enable --now mailbox`.

```ini
[Unit]
Description=Mailbox
After=network-online.target bluetooth.target

[Service]
User=pi
WorkingDirectory=/home/pi/IDD_PROJ
ExecStart=/usr/bin/python3 -m mailbox.box
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```
