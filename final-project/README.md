# Escape Together

**IDD Final Project · Fall 2026**

**Jindi Chai (jc3892) and Sina Liu (sl3733)**

![Our two finished cardboard game consoles](docs/images/748a9cdce152b62e2fba3f823def8d51.jpg)

Escape Together is a game for two people, played with two small physical consoles and separate browser screens. Players use hand gestures, mouth movements, colored objects, light, joysticks, and recorded voice messages to finish three challenges together.

We wanted both players to have a reason to talk and pay attention to each other. One person cannot control the whole game or see all the information. Sometimes the players divide control of the same character; sometimes one has a clue that only the other can use.

This page follows our development from the first controller tests to the class show and the changes we made afterward. The rebuild section describes the code in this repository. Some screenshots show earlier versions, which are marked in their captions.

**Quick links:** [How to play](#how-to-play) · [Game code](escape-together/) · [Hardware prototype code](hardware-prototypes/) · [Cutting and decoration files](design/) · [After the show](#7-changes-after-the-show) · [Rebuild instructions](#rebuild-the-project) · [Final demo video](#final-demo-video) · [Team contributions](#team-contributions)

## How to play

**Game 1 — Face to face.** A's thumb–index spacing controls the eyes, and B's mouth opening controls the mouth. Each person first saves comfortable closed and open poses. Both need to match the target together for 1.2 seconds. The current version has one face match, followed by a success screen.

**Game 2 — Guide together.** A steers left/right and B steers up/down. The road to the first checkpoint is already visible. At the checkpoint, A presents a yellow object to the color sensor and B covers the light window. Both tasks must be complete before the remaining fog clears. They then continue to the exit. Going off the road returns the piece to the latest checkpoint. The current live version has one sensing task and one recovery checkpoint.

Earlier screenshots and the earlier check-off clip show red/light and yellow/dark sensing rounds. We later shortened the game. The current targets are defined in [game_server.py](escape-together/game_server.py).

**Game 3 — Picture & voice.** B is the speaker first and A is the decoder. The speaker holds the separate button while talking and releases it to send the recording. The decoder presses their own button to listen, then uses left/right to choose a dial and up/down to change its symbol. The bird tells them whether to keep or reverse the picture order. A matching code opens after the joystick rests at neutral for 0.5 seconds; the separate button can also check it. After the first lock, both players confirm and swap roles.

The game sends recorded audio. It does not use speech recognition to solve the clue. The players do the interpretation themselves, and each receives only their role's screen information.

## 1. Starting idea and project plan

### Big idea

We started with a two-player escape game in which both people had to work on the same problem. The room and puzzles would appear in a browser, while physical controllers would connect the players to it. We wanted a small game that could run on a desk, with one shared system for reading inputs, showing feedback, and checking progress across the challenges.

Our [original project plan](docs/planning/original-project-plan.docx) proposed **one Raspberry Pi 5 and two Qwiic Twist rotary controllers**, one for each person. Each knob supported turning and pressing, so we hoped to reuse the same pair throughout the game. The [early game specification, version 0.1](docs/planning/early-game-specification.docx) developed the face and maze rules further and introduced joysticks for navigation.

The first two games were the main goal. The third was an extra challenge we would add once the first two and the hardware connection were stable.

| Challenge | Original plan | Final direction |
| --- | --- | --- |
| Face Calibration | Both knobs affect both the eyes and mouth. One raises the eyes and smile; the other raises the eyes but lowers the smile. Players have to adjust together to match a target face. | A's camera-tracked finger spacing controls the eyes, and B's camera-tracked mouth opening controls the mouth. They still need to match together. |
| Coordinate Navigation | One person sets horizontal speed and the other sets vertical speed. The first plan used knobs; the early specification changed this to joysticks that stop movement when released. | Keep the shared joystick steering and add a color/light task that reveals the next part of the road. |
| Exit Unlock | One player has private instructions; the other adjusts a controller and presses to submit. They exchange roles. The specification left the details open. | A picture-and-symbol puzzle with recorded clues, a separate talk button, speaker playback, and a role swap. |

The cut-paper style was already part of the early specification. We wanted simple geometric faces, layered paper shapes, and a playful illustrated map. Later, I brought the same colors and shapes into the cardboard consoles.

### Timeline

The original schedule focused on getting the inputs working first, then building the games, testing with pairs, and refining the physical controls. The table keeps those planned stages alongside what developed later.

| Period | Original planned work | Development and updates |
| --- | --- | --- |
| November 11–17 | Confirm the available modules, cables, and adapter. Try the cooperative interaction with simulated inputs. | The starting proposal used two rotary controllers and one Pi. We planned to confirm the kit before buying more parts. |
| November 18–24 | Connect the controllers to the Pi and browser. Add calibration, feedback, success detection, and restart. Build the face game and begin navigation. | On November 18, button, encoder, and joystick readings were tested and displayed together in a browser. |
| November 25–30 | Connect the games, add the exit challenge if the core was stable, and test with pairs of players. | We developed the browser prototypes and paper artwork while hardware integration continued. The third game became a private picture-and-symbol puzzle. |
| December 1–6 | Fix issues from testing, secure the controls, check the full game, and prepare documentation and video. | We revised the inputs around cameras, color/light sensing, and recorded audio. Local audio/input checks were recorded on December 2; we tested all three revised interactions on the physical setup on December 4. |
| December 7 | The original plan listed this as final submission. | The course schedule uses this date for the final presentation. More than ten classmates tried our game at the show. |
| December 8–14 | Wrap up the work | Improve the instructions based on class feedback, organize the code and design files, and finish the write-up and testing video for December 14. |

The detailed development process and the changes after the show are recorded in the sections below.

### Parts needed

The original parts list was small: two Qwiic Twist modules, one Pi 5 with power and storage, a compatible Qwiic adapter, at least two cables, two controller housings, and an existing computer/display. Cameras and microphones were not part of that plan.

The revised interactions needed two complete stations. Each person now needs their own camera, microphone, speaker, sensor, joystick, and button because both people take active roles throughout the game.

| Part | Original proposal, for the pair | Final build, for the pair |
| --- | --- | --- |
| Raspberry Pi 5, power supply, and storage | 1 set | 2 sets |
| Main controls | 2 Qwiic Twist rotary modules | 2 Qwiic joysticks and 2 separate Qwiic buttons with LEDs |
| I²C/Qwiic connection | 1 compatible adapter and at least 2 cables | A compatible adapter and enough cables for each station's local bus |
| USB webcams | Not required | 2, for hand and mouth tracking |
| APDS-9960 color/light sensors | Not required | 2, for A's color task and B's light task |
| USB microphones and speakers | Not required | 2 microphones and 2 speakers |
| Display | 1 existing computer/display | 2 separate browser views |
| Housing | 2 controller housings and mounting materials | 2 cardboard consoles with printed decoration and hardware supports |
| Color samples | Not required | A shared red/yellow/blue set for calibration; yellow is the final maze target |

The Qwiic Twist modules were the proposed controls. The first hardware tests used a seesaw encoder, button, and joystick; the final game uses the joystick/button setup above. The full connection details, fabrication files, and installation steps are in the [rebuild guide](docs/REBUILD.md).

### Fall-back plan

Our original minimum was **two finished challenges: face matching and navigation**. If there was not enough time, we would simplify or remove the exit challenge and finish with an on-screen escape sequence. We ended up keeping all three.

We also planned these backups:

- If the Qwiic Twist modules were unavailable or unreliable, use rotary potentiometers with a compatible analog-to-digital converter.
- Keep keyboard simulation available so frontend work could continue while the hardware was being connected.
- If the connection to the display computer caused problems, try running the browser directly on a Pi with a connected display.

The final hardware changed before we needed the potentiometer option. We kept mock inputs for development and added recalibration and a clearly marked manual confirmation option for difficult color/light readings. That confirmation only covers the individual player's sensing task; both players are still needed to continue.

Across these changes, the goal stayed the same: each person contributes control or information that the other person needs.

## 2. First hardware prototype — November 18

Sina first checked whether we could read the physical inputs and get their values into a browser. The early setup used a Raspberry Pi 5, a Pi Servo pHAT for its Qwiic connection, a Qwiic button, a seesaw rotary encoder, and a Qwiic joystick.

We tested button press/release, encoder counts, and the joystick's horizontal, vertical, and press values. A Python server then sent the readings together over WebSocket to a simple browser page. This gave us a working input path before adding the game.

The code from this stage is in [hardware-prototypes/](hardware-prototypes/). The rotary encoder and the optional VCNL4040 sensor belong to that earlier stage; the finished game does not need them.

## 3. Building the screen prototypes

I worked on the frontend and the feedback players would see while Sina worked on the hardware and backend. We used mock states to try the roles, success screens, error messages, and controls before every sensor was connected.

### Face matching

The early face prototype used simple eye and mouth values. It helped us check whether players could tell which part they controlled and when both parts matched the target.

![Early face-matching visual test](docs/images/f0afebc738fb180ccb9311a3f3dfd485.png)

*Early screen-only visual test of the target and current face.*

We then gave the face a more playful paper style. Forest green, cream, yellow, coral, mint, and lilac became the colors used across the game and the physical boxes.

![Face-matching interface studies in Figma](docs/images/figma.webp)

*Interface studies, from an early calibration layout to the cut-paper face and expression variations.*

We tried several layouts and expressions before settling on the paper face. These studies helped us compare the target and current face and keep the eye and mouth feedback clear as the visual style changed.

### Shared navigation

The first maze was a plain path with a moving point. That was enough to work on the shared control: A moves horizontally and B moves vertically. A diagonal section needs both people to coordinate.

<table>
  <tr>
    <td><img src="docs/images/3e3ee45052afc40f1a8fdad4b3f0b8b8.png" alt="Early maze with a plain path" width="440"></td>
    <td><img src="docs/images/5f6995bdcb01a3a567ca3574f320d090.png" alt="Later maze with trees and a paper landscape" width="440"></td>
  </tr>
  <tr><td>Early movement prototype.</td><td>Later paper landscape and checkpoint artwork.</td></tr>
</table>

I wanted the map to feel like a place the players were exploring together. I used simple paper shapes and a warm color palette to connect it with the face game. The landscape gives the route some context, while clear start, checkpoint, and exit markers help players follow their progress. The aim was to keep it playful and make the shared goal easy to see.

### Picture and voice puzzle

The third game started with two different screens. The speaker had a private picture card, and the decoder had a picture key and a symbol lock. We kept those screens separate so the players needed each other's information.

![Earlier speaker interface with its secret picture card and paper radio](docs/images/3a3b459de1189d020aa2f64dd5c54645.png)

*An earlier speaker interface. The recording controls here were part of the frontend prototype; the final physical version uses the separate talk button.*

The first layouts were too spread out and needed too much scrolling. I made the picture clues larger, brought the controls closer together, and changed the recording area into a paper radio. The decoder's lock became three large dials with a clear focus ring. These changes made it easier to connect the joystick movement to what was selected on screen.

## 4. Revising the physical interactions — early December

After the functional check-off feedback, we changed how people interacted with the game. We wanted the player's body and surroundings to have a larger role.

| Game | Earlier idea | Revised interaction |
| --- | --- | --- |
| Face matching | Adjust the face using controllers. | A changes the spacing between thumb and index finger in front of a camera. B opens and closes their mouth in front of the other camera. |
| Navigation | Steer together with two joystick axes. | Keep the shared steering, then add a task involving a real colored object and the light reaching the sensor. |
| Exit puzzle | Exchange instructions and submit controller settings. | Record and send a spoken description with a physical button. The partner listens through their Pi speaker and sets the symbol lock. |

On December 2, we had checked local recording and playback, the new button, and raw sensor readings. Those checks did not yet prove the whole two-player game worked. On December 4, we tested all three revised challenges together on the physical setup and confirmed that their interaction functions were working.

### Early functional demos

These clips show the version we had at this stage. We kept developing the game afterward, so some details differ from the current build.

- [Game 1 — Camera-based face matching](https://drive.google.com/file/d/1mr078OeYBXeStPmTRLa-mWrzfRJytQTQ/view?usp=drive_link)
- [Game 2 — Environmental sensing and shared navigation](https://drive.google.com/file/d/1cH4r75Y2pPNw4Ljd9IzT7jYMzqusoBoX/view?usp=drive_link)
- [Game 3 — Recorded clues and symbol decoding](https://drive.google.com/file/d/1UJ8b4unrLdFs79X3wIqciEyLnslUMDQ4/view?usp=drive_link)

## 5. Making the console

The electronics needed a home that was small enough to put on a desk and easy to understand. I first explored a simple rectangular box with a horizontal control surface.

![Early compact rectangular console concept](docs/images/0b4c0eaf538bd1ddb359267133aebf5a.png)

*Early layout concept. This drawing is not the final enclosure.*

The basic box worked as a layout idea, but I wanted a more playful shape. I explored a small robot, a radio, and an old brick phone. We chose the phone direction because it also fit the push-to-talk interaction in Game 3.

![AI-assisted brick-phone enclosure concept with component callouts](docs/images/exec-3057d211-526a-444e-8441-d894436fe696.png)

*AI-assisted appearance exploration.*

### Layout changes

I went through several enclosure versions. The changes were mostly practical:

- Remove the tall camera support. The camera already has a folding stand, so it can sit on the flat rear edge.
- Make the control deck a real sloped surface, as shown in the phone concept.
- Reduce empty space and keep the planned body under 20 cm on each side.
- Use a simple six-part cardboard structure. Remove the extra reinforcing strips and bottom strap holes from the drawing.
- Keep openings for the sensor, joystick, button, speaker, microphone, and cables.

The final physical layout has the sensor window and button on the left, the joystick on the right, and the webcam above the speaker grille. This differs from the earlier concept's joystick-left layout.

The component measurements used during the design were:

| Component | Measurement supplied during development |
| --- | --- |
| Webcam body | 70 × 25 × 15 mm, excluding its folding stand |
| APDS-9960 board | 18 × 30 mm |
| Joystick cap | About 30 mm diameter |
| Exposed button | About 15 × 12 mm |
| Cardboard | V8 drawing assumes a nominal 4 mm thickness; check the actual stock before cutting |

The Pi with its plugs and the oval speaker also need a dry fit inside the shell. Their complete installed measurements are still to add: **___**.

### Cutting, fitting, and decoration

The V8 source drawing uses a 190 × 180 × 155 mm body, with a 182 × 180 mm base panel. The cut sheet contains a base, two side profiles, one front piece with two folds, a rear top, and a removable back. Red lines are cuts; blue lines only mark folds.

![V8 cutting layout and panel descriptions](docs/images/download-1.png)

![Laser-cutting layout for the cardboard enclosure](docs/images/laser-cutting.webp)

*Panel layout used while preparing the cardboard enclosure for cutting.*

We laid out the panels and hardware openings before cutting the cardboard, then checked the fit with the actual components after assembly.

![Undecorated cardboard consoles during fitting](docs/images/paper-prototype.webp)

*The two cardboard shells during fitting, before the printed decoration was added.*

We placed the cameras, sensors, buttons, and joysticks in their openings to check the layout and adjust the fit before finishing the outside.

We found a size mismatch when fitting the printed covering. I measured the actual cut base at about 135 × 140 mm, while the artwork was based on the larger drawing. The scale ruler was correct, so changing the ruler would not solve it. We reduced the decoration uniformly to 135/182, or about 74.18%. The resulting base covering is 135 × 133.52 mm, leaving a small uncovered depth margin rather than stretching the artwork.

I also made a separate-elements version in case a full panel did not fit well. The decoration has extra color around the controls, and we cut the actual openings after placing it because the holes had been adjusted during fitting. Finally, the full-panel set was rearranged from six Letter pages onto three without changing its size.

![Applying the printed decoration to the cut cardboard shell](docs/images/83f40b20a8f4b17b1135ad6505a15d8a.jpg)

The original cut files and the later decoration scale are both archived. For a new build, measure the shell and the real components first. Scaling the whole cutting sheet also shrinks its holes, so the hardware openings need to be checked separately. A measured drawing of the final hand-adjusted openings is still to add: **___**.

## 6. Class show and feedback

![Classmates trying Escape Together at the final show](docs/images/class-final-show.jpg)

At the December 7 final show, more than ten classmates, TAs and guest tried our game. We received mostly positive feedback about the gameplay: people found it fun and thought it had some challenge. Two problems came up repeatedly:

| Feedback from the show | What we changed |
| --- | --- |
| The whole experience felt long compared with other projects. | We added separate entry and exit options for each challenge, so players can leave or switch challenges at any time. This lets them choose what to play based on their interests and available time, without getting stuck on a challenge that feels too long or too difficult. |
| Instructions were not clear enough. The original text was small and needed careful reading. | We added dedicated instruction screens with a picture of the machine and highlights showing which controls to use in that game. |

## 7. Changes after the show

We changed the starting flow so players could learn the box before trying to solve a puzzle. The new order is:

**Meet the machine → Choose a challenge → See that game’s controls → Play.**

The opening tutorial explains the box once. The shorter reminder before each challenge then shows only the controls needed for that game. Players can reopen it with **How to play**, and both people confirm when they are ready. They can also leave or choose another challenge to suit their time and interests.

### First, a short tutorial for the box

We added these four cards before player selection. Each uses a picture of our console and points to one part of it, so players can find the real control while reading.

<table>
  <tr>
    <td valign="top" width="50%"><img src="docs/images/updated%20ver./%E6%88%AA%E5%B1%8F2026-12-07%2021.32.38.png" alt="Opening tutorial card 1: webcam and hand or mouth movement" width="440"><p><strong>1. Meet your machine.</strong> Find the camera and learn how hand and mouth movements are used.</p></td>
    <td valign="top" width="50%"><img src="docs/images/updated%20ver./%E6%88%AA%E5%B1%8F2026-12-07%2021.32.50.png" alt="Opening tutorial card 2: joystick" width="440"><p><strong>2. Tilt the stick.</strong> Learn where the joystick is and how to move it.</p></td>
  </tr>
  <tr>
    <td valign="top" width="50%"><img src="docs/images/updated%20ver./%E6%88%AA%E5%B1%8F2026-12-07%2021.32.55.png" alt="Opening tutorial card 3: color and light sensor window" width="440"><p><strong>3. Find the little window.</strong> See where to present an object or change the light.</p></td>
    <td valign="top" width="50%"><img src="docs/images/updated%20ver./%E6%88%AA%E5%B1%8F2026-12-07%2021.32.59.png" alt="Opening tutorial card 4: talk button and audio" width="440"><p><strong>4. Hold. Talk. Let go.</strong> Learn how the button is used to record and send a message.</p></td>
  </tr>
</table>

After the introduction, players choose their role and the game they want to try.

<img src="docs/images/updated%20ver./%E6%88%AA%E5%B1%8F2026-12-07%2021.33.08.png" alt="Challenge selection after the opening machine tutorial" width="440">

### Game 1 — Face to face

The new camera reminder comes before the challenge. The face-matching goal stays the same; players get the explanation before they have to follow the moving face.

<table>
  <thead><tr><th width="50%">Before</th><th width="50%">After</th></tr></thead>
  <tbody>
  <tr>
    <td valign="top" width="50%"><p><strong>Before starting:</strong> Players read the small instructions beside the game. There was no separate screen pointing out the camera.</p></td>
    <td valign="top" width="50%"><img src="docs/images/updated%20ver./%E6%88%AA%E5%B1%8F2026-12-07%2021.33.29.png" alt="After: face-game reminder highlights the camera" width="440"><p><strong>1. See this game’s controls.</strong> The reminder points to the camera and explains A’s hand input and B’s mouth input.</p></td>
  </tr>
  <tr>
    <td valign="top" width="50%"><img src="docs/images/0a331a5a8af98a117d2464374b81fd44.png" alt="Before: face game with calibration and written instructions" width="440"><p><strong>Play:</strong> Calibration, instructions, and face matching shared the same screen.</p></td>
    <td valign="top" width="50%"><img src="docs/images/updated%20ver./%E6%88%AA%E5%B1%8F2026-12-07%2021.33.48.png" alt="After: face challenge following its camera reminder" width="440"><p>We removed or simplified test buttons and text that players did not need, making the interface cleaner.</p></td>
  </tr>
  </tbody>
</table>

### Game 2 — Guide together

The reminder introduces the sensor window and joystick together. We wanted players to know where to scan, cover the light, and steer before seeing the task on screen.

<table>
  <thead><tr><th width="50%">Before</th><th width="50%">After</th></tr></thead>
  <tbody>
  <tr>
    <td valign="top" width="50%"><p><strong>Before starting:</strong> The flow went into setup and written instructions. Players had to work out which parts of the box they needed.</p></td>
    <td valign="top" width="50%"><img src="docs/images/updated%20ver./%E6%88%AA%E5%B1%8F2026-12-07%2021.34.10.png" alt="After: maze ready screen highlights joystick and sensor" width="440"><p><strong>1. Check the tools and get ready.</strong> The reminder shows the sensor window and joystick before both players confirm.</p></td>
  </tr>
  <tr>
    <td valign="top" width="50%"><img src="docs/images/%E6%88%AA%E5%B1%8F2026-12-07%2021.15.04.png" alt="Before: maze calibration page" width="440"><p><strong>1. Calibrate.</strong> The earlier flow opened with the setup page.</p></td>
    <td valign="top" width="50%"><img src="docs/images/updated%20ver./%E6%88%AA%E5%B1%8F2026-12-07%2021.35.24.png" alt="After: maze calibration screen when recalibration is needed" width="440"><p><strong>2. Set up if needed.</strong> This screenshot shows the revised calibration page. The current code loads saved references first; players can choose Recalibrate when needed.</p></td>
  </tr>
  <tr>
    <td valign="top" width="50%"><img src="docs/images/%E6%88%AA%E5%B1%8F2026-12-07%2021.16.51.png" alt="Before: sensing task with instructions and a small maze" width="440"><p><strong>2. Complete the sensing task.</strong> Players followed the text prompts for the object and light.</p></td>
    <td valign="top" width="50%"><img src="docs/images/updated%20ver./%E6%88%AA%E5%B1%8F2026-12-07%2021.36.44.png" alt="After: maze sensing screen with illustrated console guidance" width="440"><p>We rewrote the game prompts to make the steps easier to follow and removed the test buttons.</p></td>
  </tr>
  <tr>
    <td valign="top" width="50%"><img src="docs/images/%E6%88%AA%E5%B1%8F2026-12-07%2021.17.10.png" alt="Before: shared maze navigation" width="440"><p><strong>3. Steer together.</strong> A controls horizontal movement and B controls vertical movement.</p></td>
    <td valign="top" width="50%"><p>The game map and interaction stayed largely the same.</p></td>
  </tr>
  </tbody>
</table>

These screenshots record the interface revision and still show the earlier red/light task. The current live checkpoint uses yellow for A and covered light for B, as described above.

### Game 3 — Picture & voice

The reminder changes with the player’s role. The speaker learns the talk-button action, while the decoder learns how to listen and use the joystick. After that, each person enters their own puzzle screen.

<table>
  <thead><tr><th width="50%">Before</th><th width="50%">After</th></tr></thead>
  <tbody>
  <tr>
    <td valign="top" width="50%"><p><strong>Before starting:</strong> Each role read its instructions on the puzzle screen. The player had to connect those instructions to the controls on the box.</p></td>
    <td valign="top" width="50%"><img src="docs/images/updated%20ver./%E6%88%AA%E5%B1%8F2026-12-07%2021.37.10.png" alt="After: speaker reminder highlights the talk button" width="440"><p><strong>1. Speaker reminder.</strong> Point out the talk button and explain hold, talk, and release.</p><img src="docs/images/updated%20ver./%E6%88%AA%E5%B1%8F2026-12-07%2021.37.16.png" alt="After: shared ready check before the voice game" width="440"><p><strong>Ready check.</strong> Both people confirm before the challenge starts.</p></td>
  </tr>
  <tr>
    <td valign="top" width="50%"><img src="docs/images/3a3b459de1189d020aa2f64dd5c54645.png" alt="Before: earlier speaker layout with picture card and radio" width="440"><p><strong>Speaker view:</strong> Earlier picture-card and recording layout.</p></td>
    <td valign="top" width="50%"><img src="docs/images/updated%20ver./%E6%88%AA%E5%B1%8F2026-12-07%2021.37.55.png" alt="After: speaker challenge with console illustration and clear recording control" width="440"><p>We adjusted the layout and added a picture of the console in the left sidebar to guide players.</p></td>
  </tr>
  <tr>
    <td valign="top" width="50%"><img src="docs/images/%E6%88%AA%E5%B1%8F2026-12-07%2021.11.24.png" alt="Before: decoder chart above the symbol lock" width="440"><p><strong>Decoder view:</strong> The picture key sat above the dials in a taller layout.</p></td>
    <td valign="top" width="50%"><img src="docs/images/updated%20ver./%E6%88%AA%E5%B1%8F2026-12-07%2021.37.27.png" alt="After: decoder chart and lock side by side" width="440"><p><strong>2. Decoder plays.</strong> Put the picture key beside the lock, keep the focused dial clear, and make the listen action easy to find.</p></td>
  </tr>
  </tbody>
</table>

The role views are shown together here for comparison. During play, each person sees only their own clues or picture key. After the first lock, they confirm and swap roles.

## Rebuild the project

The [step-by-step rebuild guide](docs/REBUILD.md) contains the parts list, wiring, enclosure assembly, software installation, calibration, and troubleshooting.

For **each station**, use a Raspberry Pi 5 with storage and power, a USB webcam, USB microphone, USB speaker, Qwiic joystick, Qwiic button, and APDS-9960, plus the compatible I²C adapter and cables. Build two cardboard shells and use two browser screens. Keep solid red/yellow/blue samples for calibration.

The main files are organized as follows:

| Folder | Contents |
| --- | --- |
| [escape-together/](escape-together/) | Current three-game implementation, frontend, runtime artwork, deployment scripts, and tests |
| [hardware-prototypes/](hardware-prototypes/) | Earlier standalone input tests |
| [design/](design/) | V8 SVG/DXF cutting files, editable generators, and Letter-size printable decoration |
| [docs/images/](docs/images/) | Development screenshots, concept images, and build photographs |
| [SOURCE.json](SOURCE.json) | Shared-code source commit and imported file records |

Both Pis run the input software; Pi A also hosts the website. Players open `http://<PI_A_IP>:8080` on their separate screens. The original cutting geometry and the smaller decoration set have different dimensions, so follow the sizing notes in the guide before making a new shell.

## Final demo video

**Video link:** (https://youtu.be/peXTJU50uk4)

## What I learned

I was mainly responsible for the hardware, backend, and connection between the two stations. At first, I spent a lot of time getting each component to work on its own: reading the button and joystick, checking the camera, and testing audio recording and playback. Once those tests worked, I thought putting everything together would be fairly straightforward. It took much longer than I expected. I learned to test the whole path from a physical action to the response on both screens, because a successful component test only tells me that one part is working.

Working with the color and light sensor was especially frustrating. We could get readings, but getting reliable results during play was harder. The object’s position, the surrounding light, and the opening in the case all needed attention. We did not fully isolate how much each factor affected the readings. Looking back, I would have tested the sensor in a rough version of the enclosure much earlier, before relying on it for a checkpoint that could stop both players from moving on.

Connecting two Raspberry Pis also made me pay more attention to setup and recovery. We had problems reconnecting devices when the network changed, and checking addresses and running processes took time away from testing the game itself. Next time, I would prepare a repeatable startup checklist earlier and test restarting both stations as part of our regular testing.

The feedback on our first version also changed how I thought about the interaction. I had been focused on getting controller data into the game, but we still needed to think about what those inputs asked players to do together. Revising the challenges helped me connect the technical work to that goal: two people adjust different parts of one face, complete different sensor tasks at the same checkpoint, and exchange clues that only their partner can use.

I am glad we got all three challenges working, but I would leave more time for people outside the team to try them. At the show, we still had to explain things that seemed obvious to us. That showed me that the instructions and feedback needed testing just as much as the hardware. Seeing classmates play together was rewarding, and it also gave us specific things to improve afterward.

## Team contributions

| Person | Main work |
| --- | --- |
| Jindi Chai | Frontend interaction, interface and visual design, enclosure development, cutting layout, and printable decoration |
| Sina Liu | Hardware, sensor integration, backend, network connection, demo shooting, and revision after feedback |
| Both | Game flow and rules, integration decisions, and testing |


We used AI tools during development for some coding help, appearance mockups, and drafting/translation. The marked concept rendering and the machine tutorial illustration are AI-assisted images. The photographs show our actual cardboard build; the screenshots show the implemented interface. The testing video is still being edited.
