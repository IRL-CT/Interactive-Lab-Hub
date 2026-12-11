# Escape Together

**IDD Final Project · Fall 2026**

**Jindi Chai (jc3892) and Sina Liu (sl3733)**

![Finished cardboard game console](docs/final-design/images/console-front.webp)

Escape Together is a game for two people, played with two small physical consoles and separate browser screens. Players use hand gestures, mouth movements, colored objects, light, joysticks, and recorded voice messages to finish three challenges together.

We wanted both players to have a reason to talk and pay attention to each other. One person cannot control the whole game or see all the information. Sometimes the players divide control of the same character; sometimes one has a clue that only the other can use.

This page follows our development from the first controller tests to the class show and the changes we made afterward. The rebuild section links to the code and setup guide in this repository. The interface studies show earlier versions, as noted in their caption.

**Quick links:** [How to play](#how-to-play) · [Game code](escape-together/) · [After the show](#7-changes-after-the-show) · [Rebuild instructions](#rebuild-the-project) · [Final demo video](#final-demo-video) · [Team contributions](#team-contributions)

## How to play

Start with the machine tutorial, choose Player A or Player B, then start a new game or select a challenge. Before each challenge, a shorter reminder shows the controls needed for that game. Both players confirm when they are ready.

**Game 1 — Face to face.** A's thumb–index spacing controls the eyes, and B's mouth opening controls the mouth. Each person first saves comfortable closed and open poses. Both need to match the target together for 1.2 seconds. The current version has one face match, followed by a success screen.

**Game 2 — Guide together.** A steers left/right and B steers up/down. The road to the first checkpoint is already visible. At the checkpoint, A presents a yellow object to the color sensor and B covers the light window. Both tasks must be complete before the remaining fog clears. They then continue to the exit. Going off the road returns the piece to the latest checkpoint. The current live version has one sensing task and one recovery checkpoint.

**Game 3 — Picture & voice.** B is the speaker first and A is the decoder. The speaker holds the separate button while talking and releases it to send the recording. The decoder presses their own button to listen, then uses left/right to choose a dial and up/down to change its symbol. The bird tells them whether to keep or reverse the picture order. A matching code opens after the joystick rests at neutral for 0.5 seconds; the separate button can also check it. After the first lock, both players confirm and swap roles.

The game sends recorded audio. It does not use speech recognition to solve the clue. The players do the interpretation themselves, and each receives only their role's screen information.

## 1. Starting idea and project plan

### Big idea

We started with a two-player escape game in which both people had to work on the same problem. The room and puzzles would appear in a browser, while physical controllers would connect the players to it. We wanted a small game that could run on a desk, with one shared system for reading inputs, showing feedback, and checking progress across the challenges.

Our [original project plan](PLAN.md) proposed **one Raspberry Pi 5 and two Qwiic Twist rotary controllers**, one for each person. Each knob supported turning and pressing, so we hoped to reuse the same pair throughout the game. The early game specification, version 0.1 developed the face and maze rules further and introduced joysticks for navigation.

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

The Qwiic Twist modules were the proposed controls. The first hardware tests used a seesaw encoder, button, and joystick; the final game uses the joystick/button setup above. The full connection details, fabrication files, and installation steps are in the [rebuild guide](ARCHIVE.md).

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

The code from this stage remains in this folder: [button_server.py](button_server.py), [button_test.html](button_test.html), and the standalone input tests. The rotary encoder and the optional VCNL4040 sensor belong to that earlier stage; the finished game does not need them.

## 3. Building the screen prototypes

I worked on the frontend and the feedback players would see while Sina worked on the hardware and backend. We used mock states to try the roles, success screens, error messages, and controls before every sensor was connected.

### Face matching

The early face prototype used simple eye and mouth values. It helped us check whether players could tell which part they controlled and when both parts matched the target.

![Face-matching interface studies in Figma](docs/images/figma.webp)

*Interface studies, from an early calibration layout to the cut-paper face and expression variations.*

We first used a simple calibration layout to make the target face, current face, and matching feedback easy to compare. We then tried a more playful paper style and several expressions while keeping the same basic eye and mouth controls. Forest green, cream, yellow, coral, mint, and lilac became the colors used across the game and the physical boxes.

### Shared navigation

The first maze was a plain path with a moving point. That was enough to work on the shared control: A moves horizontally and B moves vertically. A diagonal section needs both people to coordinate.

I wanted the map to feel like a place the players were exploring together. I used simple paper shapes and a warm color palette to connect it with the face game. The landscape gives the route some context, while clear start, checkpoint, and exit markers help players follow their progress. The aim was to keep it playful and make the shared goal easy to see.

### Picture and voice puzzle

The third game started with two different screens. The speaker had a private picture card, and the decoder had a picture key and a symbol lock. We kept those screens separate so the players needed each other's information.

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

The basic box worked as a layout idea, but I wanted a more playful shape. I explored a small robot, a radio, and an old brick phone. We chose the phone direction because it also fit the push-to-talk interaction in Game 3.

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

The Pi with its plugs and the oval speaker also need a dry fit inside the shell before the panels are fixed in place.

### Cutting, fitting, and decoration

The V8 source drawing uses a 190 × 180 × 155 mm body, with a 182 × 180 mm base panel. The cut sheet contains a base, two side profiles, one front piece with two folds, a rear top, and a removable back. Red lines are cuts; blue lines only mark folds.

![Laser-cutting layout for the cardboard enclosure](docs/images/laser-cutting.webp)

*Cutting layout for the front panel, base, back, and two sloped sides.*

We laid out the panels and hardware openings before cutting the cardboard. The side pieces give the console its sloped shape, while the front panel includes openings for the controls and speaker grille. We still needed to check the fit with the actual components after assembly.

![Undecorated cardboard consoles during fitting](docs/images/paper-prototype.webp)

*The two cardboard shells during fitting, before the printed decoration was added.*

We assembled both shells and placed the cameras, sensors, buttons, and joysticks in their openings. This let us check the layout with the actual hardware and adjust the fit before finishing the outside.

We found a size mismatch when fitting the printed covering. I measured the actual cut base at about 135 × 140 mm, while the artwork was based on the larger drawing. The scale ruler was correct, so changing the ruler would not solve it. We reduced the decoration uniformly to 135/182, or about 74.18%. The resulting base covering is 135 × 133.52 mm, leaving a small uncovered depth margin rather than stretching the artwork.

I also made a separate-elements version in case a full panel did not fit well. The decoration has extra color around the controls, and we cut the actual openings after placing it because the holes had been adjusted during fitting. Finally, the full-panel set was rearranged from six Letter pages onto three without changing its size.

![Decorated console after fitting the hardware](docs/final-design/images/console-angle.webp)

For a new build, measure the shell and the real components first. Scaling the whole cutting sheet also shrinks its holes, so the hardware openings need to be checked separately. The [physical build guide](docs/final-design/BUILD_GUIDE.md) records the available construction references and sizing notes.

## 6. Class show and feedback

At the December 7 final show, more than ten classmates, TAs, and guests tried our game. We received mostly positive feedback about the gameplay: people found it fun and thought it had some challenge. Two problems came up repeatedly:

| Feedback from the show | What we changed |
| --- | --- |
| The whole experience felt long compared with other projects. | We added separate entry and exit options for each challenge, so players can leave or switch challenges at any time. This lets them choose what to play based on their interests and available time, without getting stuck on a challenge that feels too long or too difficult. |
| Instructions were not clear enough. The original text was small and needed careful reading. | We added dedicated instruction screens with a picture of the machine and highlights showing which controls to use in that game. |

## 7. Changes after the show

We changed the starting flow so players could learn the box before trying to solve a puzzle. The new order is:

**Meet the machine → Choose a player → Start a new game or choose a challenge → See that game’s controls → Play.**

The opening tutorial explains the box once. The shorter reminder before each challenge then shows only the controls needed for that game. Players can reopen it with **How to play**, and both people confirm when they are ready. They can also leave or choose another challenge to suit their time and interests.

### First, a short tutorial for the box

We added four cards before player selection. Each uses a picture of our console and points to one part of it, so players can find the real control while reading:

1. **Meet your machine.** Find the camera and learn how hand and mouth movements are used.
2. **Tilt the stick.** Learn where the joystick is and how to move it.
3. **Find the little window.** See where to present an object or change the light.
4. **Hold. Talk. Let go.** Learn how the button is used to record and send a message.

After the introduction, players choose their role and the game they want to try.

### Game 1 — Face to face

Previously, calibration, instructions, and face matching shared the same screen. The new camera reminder explains A’s hand input and B’s mouth input before the challenge starts. We also removed or simplified test buttons and text that players did not need, making the interface cleaner.

### Game 2 — Guide together

The reminder introduces the sensor window and joystick together. We wanted players to know where to scan, cover the light, and steer before seeing the task on screen. The current code loads saved sensor references first; players can choose **Recalibrate** when needed. We rewrote the prompts to make the steps easier to follow and removed the test buttons. The map and shared steering stayed largely the same.

### Game 3 — Picture & voice

The reminder changes with the player’s role. The speaker learns the talk-button action, while the decoder learns how to listen and use the joystick. Both people confirm before entering their own puzzle screens.

We adjusted the speaker layout and added a picture of the console in the left sidebar to guide players. On the decoder screen, we put the picture key beside the lock, kept the focused dial clear, and made the listen action easier to find. During play, each person sees only their own clues or picture key. After the first lock, they confirm and swap roles.

## Rebuild the project

The [step-by-step rebuild guide](ARCHIVE.md) contains the parts list, wiring, enclosure assembly, software installation, calibration, and troubleshooting.

For **each station**, use a Raspberry Pi 5 with storage and power, a USB webcam, USB microphone, USB speaker, Qwiic joystick, Qwiic button, and APDS-9960, plus the compatible I²C adapter and cables. Build two cardboard shells and use two browser screens. Keep solid red/yellow/blue samples for calibration.

The main files are organized as follows:

| Location | Contents |
| --- | --- |
| [escape-together/](escape-together/) | Current three-game implementation, frontend, runtime artwork, deployment scripts, and tests |
| [ARCHIVE.md](ARCHIVE.md) | Setup, wiring, software installation, operation, and troubleshooting |
| [docs/final-design/](docs/final-design/) | Physical build guide and console photographs |
| [docs/images/](docs/images/) | Interface studies, cutting layout, and enclosure prototype photograph |
| [docs/functional-checkoff/](docs/functional-checkoff/) | Revised interactions and earlier functional demonstrations |

Both Pis run the input software; Pi A also hosts the website. Players open `http://<PI_A_IP>:8080` on their separate screens. The original cutting geometry and the smaller decoration set have different dimensions, so follow the sizing notes in the guide before making a new shell.

## Final demo video

[Watch the final demo on YouTube](https://youtu.be/peXTJU50uk4)

## What I learned

Working with physical devices turned out to involve more things than I expected. We had a lot of trouble getting reliable color readings from the APDS-9960. I suspect our case did not let enough light reach the sensor, and the readings may also have varied because of the sensor itself. We did not fully work out how much each factor affected it. If we had thought about these problems earlier, we could have tested the sensor inside a simple case before making color detection part of the game, or designed a task that was less sensitive to the lighting.

The case also took much more time and effort than I expected. The dimensions had to account for the boards, plugs, wires, and the way people would use the controls. Once we cut and assembled a part, changing it often meant making it again. I learned to be more careful with measurements and to leave time for fitting the actual hardware before finishing the outside.

I also learned how much instructions matter. At the class show, we spent a lot of time explaining what to do because the original instructions were small and easy to miss. Clear, short instructions can save a lot of that explanation and let players learn the rules as they play. That is why we added separate instruction screens that point to the controls needed for each game.

One question I am still thinking about is how to balance gameplay, visuals, and physical interaction in a game that needs a screen. We wanted the screen to make the puzzles fun and easy to follow, while also giving players a reason to move their bodies and interact with things around them. I do not think we have a perfect answer yet. This final version is the best solution we have reached so far, and there is still a lot we could improve.

Overall, I am happy with what we made. We built the networked two-player puzzle game we started out wanting to make, with separate stations and tasks that require people to share information and work together. Seeing classmates play it and enjoy the challenge made the time we spent on it feel worthwhile.

## Team contributions

| Person | Main work |
| --- | --- |
| Jindi Chai | Frontend interaction, interface and visual design, enclosure development, cutting layout, and printable decoration |
| Sina Liu | Hardware, sensor integration, backend, and network connection |
| Both | Game flow and rules, integration decisions, and testing |


We used AI tools during development for some coding help, appearance mockups, and drafting/translation. The appearance mockups and the machine tutorial illustration are AI-assisted images. The photographs show our actual cardboard build; the screenshots show the implemented interface.
