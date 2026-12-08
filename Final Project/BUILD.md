# Rebuild guide: Interactive Mailbox

This guide lists everything you need to build the mailboxes again from zero: parts, fabrication files, wiring, software and calibration. Read it with the main [README](README.md) (what the project is and why) and the software manual [`code/README.md`](code/README.md) (every software detail).

> **Items marked `TODO (team)`** are facts that the files in this repo do not record yet (the plywood and laser settings, and the magnets). Everything else comes from the CAD files, the code, the photos, or the team.

## 0. What you are building

- **Two mailboxes, same wooden body.** One works as the **sending box**: it has the camera, the LED light, the trapdoor servo and the flag servo. The other works as the **receiving box**: it has the Bluetooth thermal printer.
- **Two Raspberry Pis**, one per box, on the same network (or linked over Tailscale).
- **The flow:**
  1. A card lands on the trapdoor.
  2. The camera detects it and takes a photo.
  3. The sending Pi cleans up the photo and sends it to the receiving Pi.
  4. The trapdoor opens and the card drops into the bottom box.
  5. The receiving Pi prints the letter, and the flag goes up.
  6. Someone presses "Letter collected" on the dashboard, and the flag goes down.

## 1. Bill of materials (final build)

| Item | Qty | Used for | Source of this fact |
|---|---|---|---|
| Raspberry Pi 5 with microSD and power supply, Raspberry Pi OS Bookworm or newer (Python 3.11+) | 2 | One controller per box | Team |
| SparkFun Pi Servo pHAT (PCA9685, I2C address `0x40`) | 1 | Drives the trapdoor and flag servos (sending Pi) | `mailbox/hardware.py`, photo `prototype-of-interior-lighting.jpg` |
| Micro servo, 9 g (the CAD uses an MS18 9 g model) | 2 | Trapdoor and flag | `3d-print/*.f3z` reference "MS18 MIZUEI SERVO 9G" |
| Webcam: any model that streams to the Raspberry Pi (shows up as `/dev/video0`). The detector was tuned at 1280×720, 30 fps, with manual exposure through `v4l2-ctl` | 1 | Letter camera at the top of the arch | Team, `code/README.md` |
| LED strip: [this one on Amazon](https://www.amazon.com/dp/B0CDKXN3T3). Powered from the Raspberry Pi; it is on all the time while connected | 1 | Even light inside the arch | Team |
| YHK-2822 pocket thermal printer (WalkPrint type, 384 dots = 48 mm print width, Classic Bluetooth) and paper rolls | 1 | Prints the letter in the receiving box | `code/README.md` |
| Plywood sheets | see §2.1 | Mailbox body and bottom box | Laser file. Thickness: `TODO (team)` |
| PLA filament (Bambu PLA Basic) | ~62 g | Flag, trapdoor rods, door hinges | `3d-print/*.gcode.3mf` |
| Magnets | `TODO (team)` | Keep the doors shut (laser file: "dangling piece to hold magnets") | Laser file |
| Wood glue | 1 | Bottom box ("glue from top of short end") | Laser file |
| Jumper wires, screws for the hinges | 1 set | Wiring and assembly | Project plan |
| VCNL4040 proximity sensor (I2C `0x60`), *optional* | 0–1 | Only if you start letters with a door sensor (`trigger = "door"`) instead of the camera | `mailbox/hardware.py` |

## 2. Fabrication

### 2.1 Laser-cut parts

**File:** [`laser-cut/Interactive_Devices_Final.ai`](laser-cut/Interactive_Devices_Final.ai) (Adobe Illustrator, 7 pages; it opens as a PDF too).

| Page | Contents |
|---|---|
| 1–3 | Every part once, with its name, size and how many to cut (see table below) |
| 4 | Mailbox cover with the living-hinge pattern |
| 5–7 | Cutting sheets: the parts nested on 48 × 24 in sheets, ready to send to the laser cutter |

Previews: [`parts-labeled.png`](laser-cut/parts-labeled.png), [`cut-sheets-1.png`](laser-cut/cut-sheets-1.png), [`cut-sheets-2.png`](laser-cut/cut-sheets-2.png).

**Parts (sizes in inches, quantity for both mailboxes):**

| Part | Size (in) | Qty | Note |
|---|---|---|---|
| Bottom box, side A | 13.75 × 1.5 | 2 + 2 | Two versions on page 1 (one with a notch), 2 of each |
| Bottom box, side B | 10.25 × 1.5 | 4 | "Glue from top of short end" |
| Bottom box, bottom | 10.25 × 14 | 2 | |
| Doors | 11.25 × 10 | 4 | Arch shape |
| Divider | 11.25 × 10 | 2 | Arch shape with a notch at the top |
| Mailbox cover / top | 28.21 × 14 | 2 | Living hinge: bends over the arches |
| Bottom of mailbox, receiving end | 9 × 10.25 | 2 | |
| Bottom of mailbox, sending end | 9.875 × 4.5 | 2 | |
| Mailbox handle A | — | 4 | |
| Mailbox handle B | — | 12 | |
| Platform for camera | — | 2 | Holds the webcam at the top of the arch |
| Dangling piece to hold magnets | 1.5 × 1 | 4 | |
| Mail flag | — | 2 | **Not used.** The final box uses the 3D-printed flag from Fusion 360 (§2.2). You can skip this part |

**Material and settings:** plywood, from the store's pre-cut plywood shelf (photo `shopping-in-home-depot.jpg`), cut down in the wood shop. Thickness, laser power, speed and kerf: `TODO (team)`.

**Before you cut, check these (lessons from our build):**
- **The rod hole and the board alignment were not exact on our cut.** Before cutting, check the hole for the trapdoor rod against the rod in [`3d-print/trapdoor_rod.f3z`](3d-print/trapdoor_rod.f3z), and check that the joined edges have the same length. If you can, model the full box in CAD first and export the parts from there.
- Do a test cut of the living-hinge pattern on scrap. It must bend over the arch without cracking.

### 2.2 3D-printed parts

All parts are PLA (Bambu PLA Basic), 0.4 mm nozzle, 0.20 mm layers, 2 walls, 15 % grid infill, textured PEI plate, nozzle 220 °C, bed 55 °C.

| Part | Design file (Fusion 360) | Print file | Printer | Supports | Time / weight |
|---|---|---|---|---|---|
| Flag, 5 mm thick (30 × 106 mm), 2 per plate | [`flag.f3z`](3d-print/flag.f3z) | [`flag_5mm.3mf`](3d-print/flag_5mm.3mf) (model), [`flag_5mm.stl`](3d-print/flag_5mm.stl) (same mesh, any slicer), [`flag_5mm.gcode.3mf`](3d-print/flag_5mm.gcode.3mf) (sliced) | Bambu Lab X1 Carbon | No | ≈ 22 min / 9.8 g |
| Trapdoor rods (2) and door hinges (2, with pins), one plate | [`trapdoor_rod.f3z`](3d-print/trapdoor_rod.f3z) (rod). Hinge: [Tinkercad "Door Hinge"](https://www.tinkercad.com/things/2qb3kvPE2im-door-hinge) | [`hingerod_X2D.gcode.3mf`](3d-print/hingerod_X2D.gcode.3mf) (sliced) | Bambu Lab X2D | Yes (tree, auto) | ≈ 2 h 44 min / 51.8 g |

| Flag model | Flag plate | Rod and hinge plate |
|---|---|---|
| <img src="3d-print/previews/flag-model.png" width="200" alt="Flag model"> | <img src="3d-print/previews/flag-plate.png" width="200" alt="Two flags on the print plate"> | <img src="3d-print/previews/hinge-rod-plate.png" width="200" alt="Two rods and two hinges on the print plate"> |

- **Notes on the files:**
  - The `.gcode.3mf` files are already sliced for those exact printers. On any other printer, slice again from the design file.
  - The rod has no ready mesh file. Export it from `trapdoor_rod.f3z` in Fusion 360 (File → Export → STL or 3MF).
  - Both Fusion designs include the 9 g servo model, so the flag and the rod fit the servo horn.
- **Credit:** the door hinge is the open design [Door Hinge on Tinkercad](https://www.tinkercad.com/things/2qb3kvPE2im-door-hinge).

## 3. Wiring

Everything electrical sits in the sending box, except the printer.

| Part | Connects to | Setting in `mailbox.toml` |
|---|---|---|
| Servo pHAT | Sending Pi's 40-pin header (I2C bus 1, address `0x40`). Enable I2C with `sudo raspi-config` → Interface Options → I2C | — |
| Trapdoor servo | Servo pHAT **channel 12** | `[trapdoor] driver = "pca9685"`, `channel = 12`, closed 0°, open 40° |
| Flag servo | Servo pHAT **channel 0** | `[flag] driver = "pca9685"`, `channel = 0`, down 0°, up 90° |
| Webcam | Sending Pi, USB (`/dev/video0`) | `[camera] device = "/dev/video0"` |
| LED strip | Power from the sending Pi. It is always on while connected; the software does not switch it | None: leave `[led]` out (it stays simulated on the dashboard) |
| Thermal printer | Receiving Pi, Bluetooth (no cable, no pairing) | `[printer] address = "<MAC>"` |
| VCNL4040 (optional) | Sending Pi, I2C bus 1, address `0x60` | `[door] sensor = "proximity"` |

> **Check the ports:** on the dashboard, use "Move to angle" to see that the right servo moves, then "Save this angle".

Servo angles use the SparkFun library's scale: 0° = 1.0 ms pulse, 90° = 2.0 ms, up to 135°.

## 4. Assembly

Photos of each stage are in the main [README](README.md#2-design-process).

1. **Bottom box.** Glue sides A and B to the bottom. Side B is glued "from the top of the short end" (laser file note). The trapdoor drops the cards into this box.
2. **Mailbox body.** Stand the arch-shaped divider and doors on the mailbox bottom pieces, and bend the living-hinge cover over the arches (photo `wood-piece-assembly.jpg`).
3. **Trapdoor.** Put the printed rod through the rod holes and connect it to the trapdoor servo, so the servo turns the flap (videos `3d-printed-rod-testing`, `trapdoor-testing`; photo `improved-rod-placement.jpg`). For the position of the trapdoor and the servo mount, follow the prototype: photo `improved-rod-placement.jpg` and the videos `3d-printed-rod-testing` and `trapdoor-testing` in the [README](README.md#22-3d-printed-rod-and-hinge).
4. **Doors.** Mount each door with **one** printed hinge, and fit magnets on the "dangling pieces" to keep the doors shut. Number of magnets: `TODO (team)`. **For a new build, use two hinges per door:** one hinge is not very stable.
5. **Camera and light.** Mount the webcam on the camera platform at the top of the arch, looking down at the trapdoor. Run the LED strip around the inside of the arch (photos `camera-placement.jpg`, `final-interior-lighting-design.jpg`). **Keep the light steady:** the detector compares every frame with a photo of the empty box.
6. **Flag.** Fix the 3D-printed flag to the flag servo horn (channel 0) and mount the servo on the outside of the sending box (video `servo-flag-testing`).
7. **Printer.** Place the thermal printer in the receiving box with room for the paper roll (the cardboard prototype showed that the cartridge needs extra space).
8. **Electronics.** Mount the Pi and the servo pHAT behind the divider, and plan the cables and power so you can reach the Pi.

## 5. Software

Full manual: [`code/README.md`](code/README.md). Short version:

1. **On both Pis:**

   ```sh
   sudo apt install python3-pil python3-numpy python3-lgpio
   ```

2. **On the sending Pi only:**

   ```sh
   sudo apt install python3-opencv v4l-utils
   ```

3. **Copy the code** (the `code/` folder) to each Pi, for example to `/home/pi/IDD_PROJ`.
4. **Configs.** Ready-made configs for the final build are in [`code/config/`](code/config/):

   ```sh
   cp config/sending-box.toml mailbox.toml     # on the sending Pi
   cp config/receiving-box.toml mailbox.toml   # on the receiving Pi
   ```

   Then edit the lines marked `CHANGE`: the shared `token`, each `peer_url`, and the printer's Bluetooth `address`. Find the address with `python3 -m mailbox.printer scan`, then test it with `python3 -m mailbox.printer test`.
5. **Run:** `python3 -m mailbox.box` on each Pi. To start it on boot, use the systemd unit in `code/README.md`.
6. **Open the dashboard** at `http://<pi>:8765/?token=<token>`. The page from either box shows both boxes.

**Try it without hardware first:** `code/demo/` runs both boxes on one laptop. See "Try it on a laptop" in `code/README.md`.

## 6. Calibration and checks (each time the box or the camera moves)

1. Empty the box. Open the detector page `http://<sending-pi>:8080/`.
2. Press "select area" and drag over the trapdoor. Then press "calibrate empty scene". Flip H/V if the writing reads backwards.
3. On the dashboard, check each part:
   - The trapdoor opens and closes ("Move to angle").
   - The flag goes up and down.
   - "Print a test page" works.
   - The link between the boxes shows "up".
4. Post a test card. All steps on the dashboard must turn green: letter seen → settled → photo → cleaned → sent → dropped → received → printed → flag up.
5. Press "Letter collected" on the receiving box. The flag goes down.

## 7. Known issues

- **No feedback to the user.** The box does not show the sender or the receiver what step it is on. During the demo, an operator watched the dashboard the whole time.
- **The printer often ignores the first Bluetooth connection attempts** ("Host is down"). The driver retries for about 30 s, and the box retries after that.
- **Light changes or a moved camera make the detector see a letter that is not there.** Recalibrate (§6).
- **Laser-cut fit.** See the checks in §2.1.

## 8. Open items for the team (`TODO (team)`)

- [ ] Plywood thickness, laser power and speed, kerf
- [ ] Number of magnets per door
