# Final Project: Interactive Mailbox

**IDD Fall 2026 · Team:**

| Name | Contact |
|---|---|
| Shifeng Hong | [sh2769@cornell.edu](mailto:sh2769@cornell.edu) |
| Jessica Chon | [jc3932@cornell.edu](mailto:jc3932@cornell.edu) |
| Arnav Whig | [aw966@cornell.edu](mailto:aw966@cornell.edu) |
| Yujing Zhou (Cynthia) | [yz3594@cornell.edu](mailto:yz3594@cornell.edu) |

Two linked mailboxes that let people exchange handwritten letters remotely. You write a card and drop it into one mailbox. A camera sees the card, takes a photo, cleans it up, and sends it over the network. The trapdoor then drops the card out of view. At the other mailbox, a small thermal printer prints the letter and a red flag goes up to say "you have mail". When the receiver collects the letter, the flag goes down.

<p align="center">
  <a href="media/videos/demo-day-user-testing-1.mp4"><img src="media/gifs/demo-day-user-testing-1.gif" width="560" alt="A visitor writes a letter and posts it into the mailbox on demo day"></a><br>
  <sub>Demo day: a visitor writes a card and posts it (3× speed). Click for the full video with sound.</sub>
</p>

## Contents of this folder

> **To build the mailbox again, start with [`BUILD.md`](BUILD.md)**: bill of materials, laser-cut and 3D-print files with settings, wiring, assembly, software setup and calibration.

| Folder | What is in it |
|---|---|
| [`BUILD.md`](BUILD.md) | Step-by-step rebuild guide |
| [`code/`](code/) | The complete mailbox software (Python, runs on each Raspberry Pi). See [`code/README.md`](code/README.md) for setup, wiring and calibration, and [`code/config/`](code/config/) for the config of each box. |
| [`docs/`](docs/) | The project plan as a [PDF](docs/idd_fall_2026_final_project_plan.pdf) and as an [interactive web page](docs/Interactive_Mailbox_Project_Plan.html) (download it and open it in a browser; GitHub does not run HTML pages). |
| [`laser-cut/`](laser-cut/) | The Adobe Illustrator laser-cutting file ([`Interactive_Devices_Final.ai`](laser-cut/Interactive_Devices_Final.ai)) and PNG previews of its pages. |
| [`3d-print/`](3d-print/) | Fusion 360 designs (`.f3z`) and Bambu Studio print files (`.3mf`, `.gcode.3mf`, `.stl`) for the flag, the trapdoor rod and the door hinge. |
| [`media/`](media/) | Photos, videos (`.mp4`, with sound) and GIF previews (play directly on this page). |

> **How to watch the videos:** every GIF on this page is a silent, shortened preview. Click a GIF to open the full `.mp4` with sound, then use **View raw** / download if GitHub does not play it in the page.

---

## 1. Project plan

### The big idea

The system uses two linked mailboxes. To send, the user drops in a handwritten letter. A camera takes a snapshot of the letter, and the Raspberry Pi sends it to the other mailbox, which raises its flag. To receive, the user sees the raised flag, opens the mailbox, and gets the letter. The full plan is in [`docs/idd_fall_2026_final_project_plan.pdf`](docs/idd_fall_2026_final_project_plan.pdf).

| Early concept sketch | Interactive project plan page (3D concept model) |
|---|---|
| <img src="media/photos/early-concept-drawing.jpg" width="400" alt="Concept sketch: letter camera, sender camera, flag and lid sensor"> | <img src="media/screenshots/project-plan-page.jpg" width="400" alt="Screenshot of the interactive project plan web page"> |

### Team and roles (from the plan)

| Person | Contact | Planned role |
|---|---|---|
| Jessica Chon | [jc3932@cornell.edu](mailto:jc3932@cornell.edu) | 3D printing and laser cutting of the mailbox parts; the flag pole and the servo mechanism |
| Arnav Whig | [aw966@cornell.edu](mailto:aw966@cornell.edu) | Pi-to-Pi messaging, the flag logic, and the backup web page that shows the letter |
| Shifeng Hong | [sh2769@cornell.edu](mailto:sh2769@cornell.edu) | Camera and vision: letter capture, sender recording, facial recognition |
| Yujing Zhou (Cynthia) | [yz3594@cornell.edu](mailto:yz3594@cornell.edu) | Lid sensor and the receiver experience: projector / printer output and clip playback |

Integration, testing and documentation were shared by everyone.

### Feature tiers

| Tier | Feature |
|---|---|
| Must have | Mailbox structure, lid open/close sensor, letter camera, Pi-to-Pi communication, servo-powered red flag |
| Nice to have | Letter output at the receiver: projector **or** small printer |
| Luxury | Sender recording camera; facial recognition with a servo-powered lid |
| Backup | Show the letter on a web page |

### Timeline

| Week | Phase | Milestone |
|---|---|---|
| Nov 11–16 | Design and order parts | CAD done, sensor and protocol chosen, parts ordered |
| Nov 17–23 | Build each module alone | Lid events, photo, message sent, flag moves |
| Nov 24–30 | Integrate and test | **Nov 30:** functional prototype |
| Dec 1–7 | Polish, stretch goals, document | Feature freeze Dec 5; **Dec 7:** final submission |

### What we built, compared with the plan

| Plan | Final build |
|---|---|
| Lid sensor starts the send | The **camera** starts the send. It compares each frame with a photo of the empty box. When a card appears and stays still, the box takes the photo. (A door sensor is still supported as an option.) |
| Projector **or** printer | **Printer**: a pocket Bluetooth thermal printer (WalkPrint-type, 384 dots wide) prints the cleaned-up letter. |
| Letter stays in the box | A servo **trapdoor** drops the card out of view after it is sent, so the same card is not sent twice. |
| Red flag on a servo | Done. The flag goes up after the print and goes down when the letter is marked collected. |
| Backup web page | Grew into a full **dashboard** that shows both boxes, every step, the photos, the log and manual controls. |
| Sender recording, face unlock (luxury) | Not built. We cut them, as the fall-back plan allowed, to focus on the core loop. |

The final flow, from [`code/README.md`](code/README.md):

```
Sending box    card lands -> detector confirms it -> 2 s to settle -> photo -> clean-up -> send -> trapdoor
Receiving box  letter arrives -> print -> flag up -> "Letter collected" -> flag down
```

---

## 2. Design process

### 2.1 Cardboard prototype

We first built the mailbox from cardboard boxes. This was fast and cheap, and it let us test where each part goes: the camera, the lighting, the trapdoor, the flag and the printer. The cardboard version showed us early that we needed **extra room for the paper cartridge** of the printer.

| Early interior layout | Prototype of interior lighting |
|---|---|
| <img src="media/photos/cardboard-prototype-early-interior-design.jpg" width="260" alt="Cardboard prototype with a card inside"> | <img src="media/photos/prototype-of-interior-lighting.jpg" width="260" alt="Raspberry Pi with servo HAT, servos and breadboard"> |

| Final interior lighting (LED strips around the arch) | First letter printed | Wireless printer test |
|---|---|---|
| <img src="media/photos/final-interior-lighting-design.jpg" width="260" alt="Cardboard box with LED strips and the camera at the top"> | <img src="media/photos/first-letter-printed.jpg" width="260" alt="Handwritten letter next to its printed copy"> | <img src="media/photos/wireless-printer-testing.jpg" width="260" alt="Team member holds the thermal printer and a print"> |

Even light matters: the camera compares each frame with a saved photo of the empty box, so the light inside must not change. LED strips around the arch gave us steady, even light.

**Mechanisms in cardboard**

| Servo flag | Trapdoor | Card dispensing |
|---|---|---|
| <a href="media/videos/servo-flag-testing.mp4"><img src="media/gifs/servo-flag-testing.gif" width="200" alt="Servo raises the red flag"></a> | <a href="media/videos/trapdoor-testing.mp4"><img src="media/gifs/trapdoor-testing.gif" width="200" alt="Trapdoor opens and closes"></a> | <a href="media/videos/dispensing-system-testing.mp4"><img src="media/gifs/dispensing-system-testing.gif" width="200" alt="Card drops through the trapdoor"></a> |

**End-to-end workflow tests in the cardboard box**

| Workflow test, part 1 (4× speed) | Workflow test, part 2 (2× speed) |
|---|---|
| <a href="media/videos/workflow-testing-pt-1.mp4"><img src="media/gifs/workflow-testing-pt-1.gif" width="400" alt="Workflow test with the cardboard mailbox, part 1"></a> | <a href="media/videos/workflow-testing-pt-2.mp4"><img src="media/gifs/workflow-testing-pt-2.gif" width="400" alt="Workflow test with the cardboard mailbox, part 2"></a> |

### 2.2 3D-printed rod and hinge

The trapdoor turns on a rod driven by a servo. We 3D printed the rod and the hinges.

**CAD and print files** (print settings are in [`BUILD.md` §2.2](BUILD.md#22-3d-printed-parts)):

| Part | Fusion 360 design | Print files |
|---|---|---|
| Flag | [`flag.f3z`](3d-print/flag.f3z) | [`flag_5mm.3mf`](3d-print/flag_5mm.3mf), [`flag_5mm.stl`](3d-print/flag_5mm.stl), [`flag_5mm.gcode.3mf`](3d-print/flag_5mm.gcode.3mf) |
| Trapdoor rod | [`trapdoor_rod.f3z`](3d-print/trapdoor_rod.f3z) | [`hingerod_X2D.gcode.3mf`](3d-print/hingerod_X2D.gcode.3mf) (rods and hinges on one plate) |
| Door hinge | Open design: [Door Hinge on Tinkercad](https://www.tinkercad.com/things/2qb3kvPE2im-door-hinge) | [`hingerod_X2D.gcode.3mf`](3d-print/hingerod_X2D.gcode.3mf) |

*The door hinge is not our design. Credit: [Door Hinge](https://www.tinkercad.com/things/2qb3kvPE2im-door-hinge) on Tinkercad.*

| How the hinge was made | Printed hinges |
|---|---|
| <a href="media/videos/how-the-hinge-was-made.mp4"><img src="media/gifs/how-the-hinge-was-made.gif" width="200" alt="Assembling a printed hinge"></a> | <img src="media/photos/hinge-printed.jpg" width="300" alt="Yellow and green 3D-printed hinges"> |

| 3D-printed rod test | Improved rod placement |
|---|---|
| <a href="media/videos/3d-printed-rod-testing.mp4"><img src="media/gifs/3d-printed-rod-testing.gif" width="400" alt="Servo turns the printed rod"></a> | <img src="media/photos/improved-rod-placement.jpg" width="400" alt="Green rod and servo across the wooden box"> |

### 2.3 Laser cutting and woodwork

We bought plywood, cut the boards down to size in the wood shop, and laser cut the parts. The top of the mailbox uses a **living hinge** pattern (the red lines in the preview), so flat plywood can bend into the arch.

| Buying wood | Boards acquired | Cutting boards in the wood shop (2× speed) |
|---|---|---|
| <img src="media/photos/shopping-in-home-depot.jpg" width="260" alt="Precut plywood shelf at the store"> | <img src="media/photos/board-acquired.jpg" width="180" alt="Plywood boards against a wall"> | <a href="media/videos/wood-workshop-clip.mp4"><img src="media/gifs/wood-workshop-clip.gif" width="180" alt="Track saw cuts the plywood"></a> |

| Laser cutting (2× speed) | Laser cutting, part 2 (1.5× speed) | Wood pieces assembled |
|---|---|---|
| <a href="media/videos/laser-cutting-clip.mp4"><img src="media/gifs/laser-cutting-clip.gif" width="180" alt="Laser cutter cuts the parts"></a> | <a href="media/videos/laser-cutting-clip-pt2.mp4"><img src="media/gifs/laser-cutting-clip-pt2.gif" width="180" alt="Laser cutter cuts curved parts"></a> | <img src="media/photos/wood-piece-assembly.jpg" width="220" alt="Arched wooden mailbox body"> |

**Laser-cutting file** ([`laser-cut/Interactive_Devices_Final.ai`](laser-cut/Interactive_Devices_Final.ai)). Labelled parts, with sizes in inches and the number of copies:

![Labelled laser-cut parts: bottom box sides, doors, cover with living hinge, divider, handles, camera platform, mail flag, magnet holder](laser-cut/parts-labeled.png)

<details>
<summary>Cutting sheets (click to open)</summary>

![Laser-cut sheets, part 1](laser-cut/cut-sheets-1.png)
![Laser-cut sheets, part 2](laser-cut/cut-sheets-2.png)

</details>

### 2.4 Software and dashboard

The software is in [`code/`](code/). Each Pi runs one program, `python3 -m mailbox.box`. It controls the camera, the servos, the light and the printer, and it serves a dashboard.

**Letter detection.** The sending box streams its webcam with the exposure, gain and white balance locked. It compares each frame with a calibrated photo of the empty box. When something new stays in the same place for 3 frames, it is a letter. After 2 s, the box takes the sharpest frame, straightens the card from its four corners, and cleans it into a black-and-white image for the printer. A blank card is not sent.

| Letter detection page (early version) | Object detection test (5× speed) |
|---|---|
| <img src="media/photos/letter-detection-interface-early-version.jpg" width="400" alt="Letter detection page showing a card in the box"> | <a href="media/videos/object-detection-system-testing.mp4"><img src="media/gifs/object-detection-system-testing.gif" width="400" alt="Screen recording of the detector finding a card"></a> |

**Dashboard.** One page shows both boxes: the step each box is on, the link between them, the camera photo, the cleaned-up letter, the last print, every part's state, a log, and buttons to run each part by hand.

| Dashboard prototype on a laptop | Dispensing interface test |
|---|---|
| <img src="media/photos/mailbox-dashboard-prototype.jpg" width="400" alt="Laptop showing the dashboard with the camera photo and cleaned letter"> | <a href="media/videos/dispensing-interface-testing.mp4"><img src="media/gifs/dispensing-interface-testing.gif" width="400" alt="Screen recording of the dashboard during a send"></a> |

<details>
<summary>Full dashboard after one letter (screenshot from the laptop demo mode in <code>code/demo/</code>, with simulated hardware)</summary>

![Mailbox tracker dashboard: sending and receiving box, each step done, camera photo, cleaned letter and printed strip](media/screenshots/dashboard-demo.jpg)

</details>

You can try the whole flow on a laptop without hardware. See "Try it on a laptop" in [`code/README.md`](code/README.md).

---

## 3. Demo day

We set up the two mailboxes for visitors on demo day. Each visitor wrote a card and posted it into the mailbox, and the mailbox ran the send flow: detect the card, take the photo, send it, and drop the card through the trapdoor.

<p align="center">
  <img src="media/photos/demo-day-team-photo.jpg" width="450" alt="The four team members give a thumbs up behind the two wooden mailboxes on demo day"><br>
  <sub>Our team on demo day with the two mailboxes: the receiving box with the printer (left) and the lit sending box with the camera (right). On the table are cards that visitors wrote.</sub>
</p>

<p align="center">
  <a href="media/videos/demo-day-user-testing-1.mp4"><img src="media/gifs/demo-day-user-testing-1.gif" width="560" alt="A visitor writes a card and posts it"></a><br>
  <sub>User test 1: a visitor writes a card and posts it (3× speed).</sub>
</p>

| User test 2 | User test 3 | User test 4 (1.5× speed) |
|---|---|---|
| <a href="media/videos/demo-day-user-testing-2.mp4"><img src="media/gifs/demo-day-user-testing-2.gif" width="270" alt="Demo day user test 2"></a> | <a href="media/videos/demo-day-user-testing-3.mp4"><img src="media/gifs/demo-day-user-testing-3.gif" width="270" alt="Demo day user test 3"></a> | <a href="media/videos/demo-day-user-testing-4.mp4"><img src="media/gifs/demo-day-user-testing-4.gif" width="270" alt="Demo day user test 4"></a> |

Full videos with sound: [test 1](media/videos/demo-day-user-testing-1.mp4) · [test 2](media/videos/demo-day-user-testing-2.mp4) · [test 3](media/videos/demo-day-user-testing-3.mp4) · [test 4](media/videos/demo-day-user-testing-4.mp4)

---

## 4. Reflection

**1. Fabrication: the laser-cut parts did not fit exactly.** There were manufacturing flaws in the laser-cut boards. The hole for the trapdoor rod was not in the exact position, and the wood boards did not align exactly. A potential improvement is to design the whole structure in CAD first, check the fit there, and then export the parts to a laser-cutting-friendly format.

**2. Interaction: the flow works, but the mailbox does not talk back enough.** The user flow we imagined works end to end. But the mailbox does not give the user a clear response at each stage. How does the sender know that the letter has been sent and dispensed? How does the receiver know when to collect the letter? Feedback such as a light, a sound, or a short message at each step would make this clear. In addition, the software layer is not yet robust: at the moment, an operator must monitor it continuously on the dashboard.

**3. What we learned.** Building a cardboard prototype is a useful way to find design flaws early. For example, the cardboard prototype showed us that we needed extra room for the printer's paper cartridge. We also learned that it takes much more work to make a working prototype feel seamless. Polishing the experience took as much effort as building the prototype, if not more.
