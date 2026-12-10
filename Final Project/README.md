# Final Project: Interactive Basketball Arcade

**Course:** Developing and Designing Interactive Devices  
**Institution:** Cornell Tech  
**Semester:** Fall 2026  
**Team Members:** Alex Yen and David Zhang

## 1. Project Overview

Our final project is a miniature interactive basketball arcade game that introduces a moving hoop and automatic score detection to the traditional basketball shooting experience. Players must adjust their timing and aim as the basketball hoop moves horizontally.

The mechanical prototype uses a servo-driven rack and pinion. The Raspberry Pi hosts a browser scoreboard that counts APDS-9960 proximity events during timed rounds. Camera tracking was developed as a separate prototype.

The complete arcade game looks like this:

<p align="center">
  <img src="imgs/FinalProduct.jpeg" width="45%">
  <br>
  <em>Figure 1: Final arcade game product</em>
</p>

<p align="center">
  <img src="imgs/Webpage.png" width="100%">
  <br>
  <em>Figure 2: Final webpage</em>
</p>

And a demonstration video can be seen here:
https://drive.google.com/file/d/19JK6R4gcbY46r-IaZLZ7qA-PFc_S7LjN/view?usp=sharing


## 2. Motivation and User Experience

Traditional basketball arcade games typically involve shooting repeatedly at a stationary basket. We wanted to introduce an additional challenge by making the target dynamic and requiring players to adapt their shots to the movement of the hoop.

Our goal is to create an engaging physical game that is easy to understand but challenging to master. Combining a moving target with automatic scoring allows players to focus on playing rather than manually tracking their successful shots.

### Game Rules and Feedback

1. Enter your nickname and NetID, then select **Start round**. Both fields are required.
2. The voice says “Game starting in…” and counts from five to one. A horn starts the shooting window and the hoop starts moving.
3. Shoot miniature basketballs at the hoop for 45 seconds. Each counted basket adds one point, briefly highlights the score, and plays a short chime. The timer changes color and the voice says “Ten seconds left.” Players can see the remaining time and the current score in the top left OLED display as well as in the laptop's webpage.
4. The voice counts down the final five seconds, then a second horn ends the round. The hoop returns to center and the browser shows the final score and rank, even when the result falls outside the top five. Equal scores share a rank.

The app runs one round at a time. Players can share a display name. Each NetID has one leaderboard entry, which updates only when the player beats their personal best. The end screen shows the round score and the rank of the saved best. The operator can change the round length at launch.

## 3. Initial Concept and Planning

### Initial Concept

The original concept was to build a miniature basketball arcade machine with a mechanically actuated hoop and a sensor based scoring system. The project was divided into three primary technical challenges:

- Designing a mechanical system capable of moving the basketball hoop horizontally.
- Detecting successful baskets reliably without counting missed shots or duplicate events.
- Integrating the mechanical and sensing systems into a cohesive interactive arcade enclosure.

### Project Timeline

The dates below are the course milestones and planned work periods. The status column reflects the evidence available for each milestone. [Course brief](../FinalProject.md)

| Date | Development milestone | Status |
| --- | --- | --- |
| November 9 | Initial concept and project planning | Moving-hoop concept and fallback options documented |
| November 11 | Team formation and concept refinement | Alex Yen and David Zhang listed as the project team |
| November 16 | Mechanical design and hardware prototyping | Rail, carriage, and enclosure prototypes documented |
| November 18 | Motor control and scoring exploration | Servo bench script, camera trackers, and proximity detector available |
| November 19 to 30 | Fabrication and system integration | Rack and pinion iterations and a mounted hoop assembly documented |
| Week of December 1 | Functional checkoff | Scheduled course checkpoint. Official outcome unconfirmed |
| December 1 to 6 | User testing, integration, and final refinements | Browser game and sensor startup verified. Participant sessions unconfirmed |
| December 7 | Final presentation | Scheduled per the course brief |
| December 14 | Final documentation submission | Due per the course brief |

### Fallback Plan

If the complete system cannot be integrated reliably, we propose prioritizing the core gameplay and developing the following alternatives:

- If continuous hoop movement is unreliable, restrict movement to a smaller range or alternate between fixed positions.
- If the rack and pinion mechanism cannot support the moving assembly, simplify the carriage or use an alternative mechanical linkage.
- If camera based scoring is unreliable, revisit proximity sensing or demonstrate scoring separately while refining detection.
- If advanced game features are incomplete, prioritize a basic playable game with hoop movement and automatic scoring.

The browser game implements the proximity path and has a hardware-free demo mode for testing the interface. The carriage studies document alternate guide geometries. A reduced travel range and fixed-position operation remain unconfirmed.

## 4. Initial Sketches and Concept Exploration

Our initial rail and carriage design consisted of a toothed rail connected to a circular sliding bar through supporting rods and rings, as shown in Figure 1. The idea was to use a rack-and-pinion mechanism to move the basketball hoop horizontally while keeping the backboard supported.

<p align="center">
  <img src="imgs/InitialDesignSlidingRod.png" width="45%">
  <img src="imgs/ProgressiveDesignsCarriage.png" width="45%">
  <br>
  <em>Figure 3: Initial sliding rod and toothed rail design.</em>
</p>

We explored several iterations in Tinkercad (Figure 3 - Right). Our first design included a relatively large platform and multiple supporting components. However, we realized that the structure was unnecessarily heavy, and we were concerned that the servo motor would struggle to move it reliably. To reduce weight, we gradually simplified the design by removing the platform, reducing the number of supporting components, and eventually eliminating the connecting rods.

During physical testing, we encountered another problem: the circular sliding bar allowed the carriage to rotate around its axis. Because the backboard and hoop extended forward, their weight caused the structure to tilt downward under gravity. To solve this, we replaced the circular guide with a rectangular, hourglass-shaped sliding bar, which prevents the carriage from freely rotating while still allowing horizontal movement. We also had to carefully think of the width size of the hourglass sliding bar, in order for the carriage to be able to move smoothly with the gear.

<p align="center">
  <img src="imgs/FinalCarriageDesign.jpeg" alt="Final Carriage Design" width="500">
  <br>
  <em>Figure 4: Final carriage design.</em>
</p>

We also realized that the toothed rail and sliding carriage did not need to be separate pieces. We therefore combined them into a single 3D-printed structure, reducing the number of components, simplifying assembly, and eliminating the need for additional connecting rods. Figure 5 compares our original round-rod mechanism with the final integrated rack-and-carriage design.

<p align="center">
  <img src="imgs/PreviousVSCurrentDesign.png" alt="Comparison Sliding Rod Designs" width="500">
  <br>
  <em>Figure 5: Comparison of initial vs. last sliding rod and toothed rail designs.</em>
</p>

Another important design consideration was the size of the gear driving the rack. Since our MG995 servo motor has a limited rotation range of approximately 180°, a small gear would produce insufficient horizontal movement, making the game less challenging and engaging. We therefore selected a gear with an 80 mm outer diameter, 38 teeth, and a 76 mm pitch diameter, providing approximately 12 cm of theoretical rack travel over 180° of rotation. This allowed us to achieve the desired movement range within our court's limited dimensions, while balancing gear size and mechanical feasibility.

## 5. System Architecture

The Raspberry Pi runs scoring, game state, and servo control in one Python process. The motor loop runs on its own thread during the round.

```mermaid
flowchart TD
    A[Browser start button, name, and NetID] --> B[Arcade server on Raspberry Pi]
    C[APDS-9960 proximity readings] --> D[Edge counter]
    D --> B
    B --> E[Live timer, score, and result in browser]
    B --> F[(SQLite completed scores)]
    B --> G[Motor sweep for the round]
    G --> H[Servo controller]
    H --> I[Servo and rack-and-pinion assembly]
```

### Mechanical Subsystem

The mechanical subsystem converts the rotational motion of a servo motor into horizontal movement using a rack and pinion mechanism. A sliding rail supports and guides the backboard and hoop assembly as it moves across the arcade enclosure.

<p align="center">
  <img src="imgs/1stWorkingDesign.jpeg" width="45%">
  <img src="imgs/ServoMotor.jpeg" width="45%">
  <br>
  <em>Figure 6: Initial vs. Final mechanical subsystem.</em>
</p>

### Scoring Subsystem

We placed the APDS-9960 proximity sensor right inside the hoop to reliably detect succesful hoops.
The sensor reports reflected-infrared proximity over I²C. The detector calibrates against the empty hoop and uses separate trigger and release thresholds, a clear period, and a cooldown. Each detected edge calls the arcade scoring logic directly, and each succesful hoop increments the score by one point. [Proximity detector](proxsensor.py)

<p align="center">
  <img src="imgs/Sensor.jpeg" width="45%">
  <br>
  <em>Figure 7: Initial sliding rod and toothed rail design.</em>
</p>

### Game Control Subsystem

The browser submits the name, NetID, and start command to `/api/start` and polls `/api/state` for the countdown, live score, and results. The server accepts points only during the active round. It saves each NetID's highest completed score in SQLite and ranks players by those scores. The first launch with an older leaderboard preserves its scores in the `scores_before_netid` table. Refreshing the browser leaves the active server-side round running. [Arcade server](arcade_web.py) · [Browser interface](web/index.html) · [Browser logic](web/arcade.js)

<p align="center">
  <img src="imgs/Webpage2.png" width="100%">
  <br>
  <em>Figure 8: Browser game interface.</em>
</p>

## 6. Materials and Components

These are the materials and components we used to build this project.

| Component | Quantity | Purpose and status |
| --- | --- | --- |
| Raspberry Pi 5 | 1 | Runs the score server and reads the sensor. [Raspberry Pi 5](https://www.raspberrypi.com/products/raspberry-pi-5/) |
| APDS-9960 breakout | 1 | Verified scoring input. The wiring below uses the Pi's 3.3 V supply. [Adafruit breakout](https://www.adafruit.com/product/3595) |
| SparkFun Qwiic OLED | 1 | Shows the timer, live basket count, and final score. [Supported OLED models](https://docs.sparkfun.com/qwiic_oled_base_py/) |
| SparkFun Pi Servo pHAT | 1 | PWM controller specified in the mechanical design. Verify the installed board and revision before wiring. [SparkFun hookup guide](https://learn.sparkfun.com/tutorials/pi-servo-phat-v2-hookup-guide) |
| Servo motor | 1 | Model FITEC FS5106B. |
| USB webcam or Raspberry Pi CSI camera | 1 for camera trials | Optional hardware for the camera prototypes. |
| Rack and pinion | 1 pair | Printed parts appear in the prototypes. A later pinion profile was also prepared for laser cutting. |
| Rail and carriage | 1 assembly | Guides the hoop. |
| Hoop, backboard, and rear supports | 1 hoop, 1 backboard, 2 supports | Printed PLA hoop and laser-cut acrylic backboard/support design. |
| Enclosure sheets | 2 sides, 1 base, 1 back in the design | 3 mm cardboard sheet. |
| Miniature basketballs | 4 | 22 mm diameter printed airless balls. . [Camera prototype](camera_score_new.py) · [Proximity detector](proxsensor.py) |
| Browser display | 1 viewing device | A laptop on the local network displays the score and handles player input. |

## 7. Mechanical Design and Fabrication

### 7.1 Arcade Enclosure

The arcade enclosure was designed using interlocking panels with finger joints. The sloped side panels create the general form of a miniature basketball arcade machine.

The enclosure design dimensions are:

| Panel | Dimensions | Quantity |
| --- | --- | --- |
| Side panels | 350 mm long, sloping from 260 mm to 60 mm in height | 2 |
| Back panel | 250 × 260 mm | 1 |
| Bottom panel | 250 × 350 mm | 1 |
| Sheet thickness | 3 mm | — |

Dry-fit the sides, base, and back. Keep the back square to the base so that the rail mounts stay aligned. Fit the rail and servo mounts before closing the enclosure. The available dimensions define the panel outlines. The original finger-joint profiles and cut-ready enclosure files are absent from the archive.

<p align="center">
  <img src="imgs/enclosure.png" width="60%">
  <br>
  <em>Figure 9: Arcade enclosure CAD.</em>
</p>

### 7.2 Moving Hoop and Rail Mechanism

The hoop and backboard sit on a sliding carriage. We mounted the guide parallel to the rack, and with the hoop and backboard fitted, we checked by hand that the carriage slided and that the teeth stayed engaged. We iterated through several designs and sizes before coming up with this final design. [Carriage studies](imgs/ProgressiveDesignsCarriage.png) · [Rail comparison](imgs/PreviousVSCurrentDesign.png)

A demo video of the moving hoop can be seen here:
https://drive.google.com/file/d/11a-vbGbP2FqpZMVSrzh3rB0zRWh76jqj/view?usp=sharing


<p align="center">
  <img src="imgs/StructureDesignCAD.png" width="60%">
  <br>
  <em>Figure 10: Moving hoop and rail mechanism CAD.</em>
</p>

### 7.3 Rack and Pinion Design

The rack and pinion were designed in Fusion 360. One gear revision reduced the nominal center bore from 6.2 mm to 5.8 mm and prepared the revised profile as an SVG for laser cutting. The final module consists of an 80 mm outer diameter, 38 teeth, and a 76 mm pitch diameter, providing approximately 12 cm of rack travel over 180° of rotation of the servo motor.

A demo video of our moving rack can be seen here: 
https://drive.google.com/file/d/1lBTrhGpsexaxvJ2UfZQ616cSlclEeNO6/view?usp=sharing

### 7.4 Basketball Hoop and Backboard

The assembly combines a printed hoop with a laser-cut backboard design. The hoop projects from beneath the rectangular target mark. Two rear support pieces were designed to attach the backboard to the carriage. Fit the hoop and backboard to the carriage, then check for tilt and binding under load. The final hoop diameter, backboard dimensions, stock, and fastener sizes are unconfirmed.

<p align="center">
  <img src="imgs/FinalHoop.jpeg" width="60%">
  <br>
  <em>Figure 10: Assembled hoop and backboad.</em>
</p>


## 8. Electronics and Software Development

### 8.1 Servo Motor Control

The motor script uses the SparkFun Pi Servo pHAT at I²C address `0x40`, on channel `0`. It keeps the existing 0°–90° sweep in 1° steps with a 10 ms pause between commands. The web server starts the sweep after the five-second countdown. At time zero, it commands the sweep midpoint of 45° and gives the servo 0.5 seconds to settle before putting the pHAT to sleep. Adjust `SERVO_CENTER` in the motor script if the installed hoop needs a different park angle inside its travel range. The same loop can run separately with `python arcade_motor.py` and stops on Ctrl+C. The loaded travel should be checked on the assembled hoop. [Motor script](arcade_motor.py) · [SparkFun hookup guide](https://learn.sparkfun.com/tutorials/pi-servo-phat-v2-hookup-guide)


DELETE????
To calibrate a build, first check the servo with the rack disengaged. Start from center and move in small increments within the servo's rated pulse range. With the carriage loaded, determine how far it can travel while retaining gear engagement and clearing the stops. Set the commanded endpoints inside that range before running a sweep on the assembled mechanism.

### 8.2 Proximity Sensor Scoring

We chose the APDS-9960 for the final arcade after it counted made baskets with high accuracy in our tests. We mounted the sensor inside the hoop so the ball passes close to it on its way through. The sensor measures reflected infrared light and sends proximity readings to the Raspberry Pi over I²C. Each accepted detection adds one point to the score shown on the OLED and in the browser. [Proximity detector](proxsensor.py)

At startup, the software measures the empty hoop to establish a baseline. A reading above the trigger threshold registers a basket. The signal must then fall below a separate release threshold and stay clear before the detector can register another one. A short cooldown helps prevent a single ball from counting twice.

### 8.3 Initial Camera-Based Approach

We first used OpenCV and NumPy to track a colored ball and the blue rim. The tracker looked for the ball above the rim, then counted a candidate basket when the ball crossed downward through the scoring area. The first camera stayed at 25 fps even though the software requested 30 fps. Fast shots could cross the scoring area between frames, making this setup unreliable for live scoring.

We then switched to a better USB camera and mounted it high on the side, looking diagonally down at the hoop. This version fit an ellipse to the rim and tracked the ball relative to that ellipse as the hoop moved. It cropped the search area, filtered stationary objects, and requested 320 × 240 at 60 fps. Basket detection was still inconsistent. Lighting may have contributed because the ball and rim were detected by color, which can shift in the captured image as lighting changes. [Diagonal USB camera prototype](camera_score_new.py)

The diagonal tracker includes controls for selecting the hoop's travel region (`c`) and calibrating the background with the court clear of balls (`b`). The `--capture-only` option measures camera throughput separately from tracking and display.

A video of our camera detection algorithm can be seen here:
https://drive.google.com/file/d/1wxwym9gQlNlN0JwKYGO1mBeaJuYAnRky/view?usp=sharing

https://drive.google.com/file/d/1GTO7qr9O6Q6OtduRXj4q-4HEEOV-wExl/view?usp=sharing
### 8.4 Game Logic and Player Feedback

The Pi reads the APDS-9960 throughout the session and counts accepted edges only during active play. Startup calibration samples the empty hoop for 2.5 seconds by default. The detector requests a reading every 5 ms at 4× gain, sets trigger and release thresholds above the measured baseline, and uses a 35 ms clear period and 500 ms cooldown. Test the sensor below the rim with clean baskets, rim bounces, and near misses at several hoop positions before relying on it to rank physical play. [Shared detector settings](proxsensor.py)

The scoreboard shows the live count and time left, then the final score, rank, and top five. It saves completed rounds across restarts. Demo mode uses a simulated basket button and a separate database. [Arcade server](arcade_web.py)

### 8.5 Wiring and Power

The wiring below covers the APDS-9960 and the servo controller.

```mermaid
flowchart LR
    A[Raspberry Pi 5] ---|3.3 V, GND, SDA, SCL| B[APDS-9960 at 0x39]
    A ---|I2C and shared ground| C[Servo controller at 0x40]
    C ---|Channel 0 signal, servo power, ground| D[Servo]
    E[Supply matched to servo and controller] --- C
    C ---|3.3 V Qwiic, if present| F[Optional OLED at 0x3C or 0x3D]
```

| Raspberry Pi physical pin | APDS-9960 breakout |
| --- | --- |
| 1, 3.3 V | `VIN` |
| 3, GPIO 2 | `SDA` |
| 5, GPIO 3 | `SCL` |
| 6, ground | `GND` |

The software polls the sensor, so its interrupt pin can remain disconnected. Connect servo signal, power, and ground on channel `0`. Match the supply to the motor's voltage and current requirements and follow the controller's documented common-ground wiring. The actual installed supply and rating are unconfirmed. For the optional camera prototypes, connect a USB webcam or use a compatible Pi CSI camera. [Adafruit wiring guide](https://learn.adafruit.com/adafruit-apds9960-breakout?view=all) · [SparkFun hookup guide](https://learn.sparkfun.com/tutorials/pi-servo-phat-v2-hookup-guide) · [Picamera2](https://github.com/raspberrypi/picamera2)

Wire with power disconnected. Keep the hoop area clear when starting the scoring process so it can calibrate. Apply servo power after checking the linkage, travel limits, and wiring. For shutdown, stop the web server or standalone motor script with Ctrl+C, then turn off servo power and shut down the Pi before disconnecting hardware.

## 9. Design Process and Iterations

### Iteration 1: Rail and Rack Alignment

During mechanical prototyping, we encountered an issue where attaching the backboard to the moving carriage caused the rail assembly to tilt forward. The added load and offset center of mass affected alignment, making it difficult for the pinion gear to drive the rack smoothly.

An early build used a printed gear and rack against a corrugated enclosure. A later build mounted the hoop and backboard on a horizontal guide, and the CAD studies explored different ways to support and constrain the carriage. Repeated loaded travel and the effect on gear engagement remain unmeasured. [Carriage studies](imgs/ProgressiveDesignsCarriage.png) · [Rail comparison](imgs/PreviousVSCurrentDesign.png)

**#TODO:** Add before and after photographs of the rail and rack alignment.

### Iteration 2: Backboard Fabrication and Support

We developed a laser cut version of the backboard and two rear support pieces from the original 3D design. This introduced an alternative fabrication approach and allowed us to explore how the backboard could be attached to the moving assembly.

Laser cutting provided a direct way to fabricate the flat board and revise the carriage interface. The later prototype shows the board and hoop mounted together. A stiffness or alignment comparison between support versions is unavailable.

### Iteration 3: Gear Bore Adjustment

The new profile reduces the pinion bore by 0.4 mm at the shaft or hub interface. The profile was also prepared as a two-dimensional cut file. The design dimensions are recorded. The fit after fabrication, retention method, and performance under load remain unconfirmed.

### Iteration 4: Scoring Detection Approach

The camera code records several issues it was designed to address, including dark backboard pixels entering the blue mask, stationary colored objects being identified as the ball, and temporary occlusion of the rim. Later versions tightened the color thresholds, cropped the search region, filtered static candidates, and briefly retained the last hoop position. The proximity path progressed from a fixed threshold to a calibrated edge detector with separate trigger and release thresholds. The Pi calibration and simulated edge tests verified the latter path at the software level. Comparative shot accuracy is unverified. [Basic APDS-9960 test](test_apds.py) · [Calibrated detector](proxsensor.py) · [Later camera tracker](camera_score_new.py)

### Additional Iteration: Timed Play and Scoreboard

The sensor utility printed a running count. The web app added round boundaries, live feedback, and saved scores. Demo mode allowed the timed flow and rankings to be checked independently. Browser testing verified a simulated basket during the round and the final result. Server testing verified that counts stop at the deadline and that completed scores persist.

### Additional Iteration: Audio Playback

We tried playing the countdown, horns, and basket chimes through a speaker connected to the Raspberry Pi. During play, some cues were too quiet and the basket chime did not play consistently after a score. We switched to browser audio so the laptop running the scoreboard also plays the game sounds through its speakers.

## 10. Functional Checkoff

The core physical interaction is a shot at a moving hoop that produces one point for a made basket. The available checks cover sensor startup and the web interaction. The official course checkoff outcome and teaching team feedback are unconfirmed.

| Check | Available result |
| --- | --- |
| Pi initializes and reads the APDS-9960 | Physical sensor calibrated and the production server reported ready |
| A proximity event reaches the scoreboard logic | Verified with simulated sensor readings |
| One player can start and complete a round in the browser | Verified in Firefox demo mode, including the final rank and leaderboard |
| Servo moves the loaded hoop without binding or losing mesh | Bench script and prototype evidence available. Repeat loaded cycle results unrecorded |
| Made shots count once, and misses score zero | Physical shot results unrecorded |
| Loaded hoop movement and automatic scoring operate together | End-to-end physical run unverified |
| An outside participant completes the interaction | Participant observation records unavailable |

**#TODO:** Add the functional checkoff demonstration video.

## 11. Technical Testing

| Test | Conditions and success criterion | Recorded result |
| --- | --- | --- |
| Empty-hoop calibration | One physical APDS-9960 startup with the hoop clear. Calibration must produce a release threshold below the trigger threshold. | Median baseline 72, 5th–95th percentile readings 71–73, trigger ≥90, release ≤79. The server started successfully during that calibration check. |
| Duplicate detection | Simulated proximity sequences with sustained high readings and a clear interval between two passes. Expect one event per pass. | The two simulated passes produced two points. Physical duplicate rate is unconfirmed. |
| Scoring window and leaderboard | Send events before play, during play, and after the deadline. Verify persistence, shared rank for ties, and rank outside the top five. | Server checks passed, including saving a completed round with the browser closed. |
| Browser flow | Complete one Firefox demo round with one simulated basket. Check the score, final rank, and leaderboard. | Passed. The narrow layout was also checked at 360 px. |
| Movement reliability and loaded travel | Repeat full usable travel with the hoop and backboard attached. Record the number of cycles and any binding or skipped teeth. | No cycle log or measured travel available. |
| Made baskets, near misses, and rebounds | Observe each shot and compare with the sensor count with the hoop stationary and moving. Aim for one point per make and zero for other shots. | No labeled shot log, sample count, or measured accuracy available. |
| Integrated gameplay | Complete a timed round with the mechanism running. Compare the final displayed score with the observer's count. | A physical integrated round remains unverified. |

For a physical trial, record the hoop position or motion state, shot outcome, sensor event count, and displayed score change for every attempt. Keep clean baskets, rim bounces, and near misses as separate trial conditions. Calculate precision as true positives divided by all detections and recall as true positives divided by all observed baskets. Report duplicate events separately. The standalone detector can log time-stamped readings and events using `--csv`. [Proximity detector](proxsensor.py)

## 12. User Testing

### 12.1 Testing Objectives

The purpose of user testing is to evaluate whether the arcade game is intuitive, engaging, appropriately challenging, and reliable during actual gameplay.

We intend to investigate:

- Whether participants understand how to play without extensive instructions.
- Whether the moving hoop makes gameplay more engaging or excessively difficult.
- Whether movement speed and range feel appropriate.
- Whether automatic scoring matches the participant's actual performance.
- Whether participants can understand the score and feedback provided by the device.
- Whether participants experience mechanical or interaction related difficulties.

### 12.2 Proposed Testing Methodology

1. Invite people outside the project team and use anonymous IDs in the write-up.
2. Give a brief introduction and let each person start a 45-second round. Observe whether they need help with the browser controls.
3. For a stationary versus moving comparison, use the same balls, round length, and starting distance. Vary which condition participants try first.
4. Log attempts, observed baskets, detections, and moments of hesitation. Ask the postgame questions below.
5. Repeat the relevant trial after a design change to assess whether it helped.

The protocol above is a proposed test. The actual participant count, session lengths, test setting, and comparison conditions are unconfirmed. Recording requires participant consent.

### 12.3 Participant Results

The project archive contains no anonymized participant logs or interview notes. A result record should include participant ID, test condition, attempts, observed makes, detected baskets, and the participant's feedback. Browser demo runs are technical verification and provide no participant findings.

### 12.4 Postgame Interview Questions

1. How easy was it to understand how the game worked?
2. How challenging was it to shoot at the moving hoop?
3. Did the movement make the game more enjoyable?
4. Did the displayed score accurately reflect your successful shots?
5. Was anything confusing or frustrating during gameplay?
6. What would you change to improve the game?
7. Would you want to play the game again? Why or why not?

### 12.5 Findings and User-Driven Improvements

Participant feedback is unavailable. The documented changes come from mechanical prototyping, sensor development, and interface verification. A follow-up participant session can test whether the start countdown leaves enough time to get ready and whether players can understand their score and rank without help.

### 12.6 User Testing Video

**#TODO:** Add a video showing real participants interacting with the device, including successful interactions, observed problems, and improvements where possible. Obtain permission before publishing identifiable footage.

## 13. Final Design

The documented prototype consists of a miniature hoop and backboard on a guided rack-and-pinion mechanism, a Raspberry Pi, an APDS-9960 scoring input, and a browser scoreboard. The browser implementation handles one timed round at a time and saves scores locally. The original plan centered on camera-based scoring. The implemented game uses proximity events, and the camera code remains available for comparison. The server starts the hoop sweep when the countdown ends and parks it in the center when the round ends.

We also incorporated a 128 × 32 SparkFun Qwiic OLED so players can see the time remaining and basket count on the arcade itself. The OLED shows the same live timer and score as the browser scoreboard and holds the final score until the next round. [OLED setup](#qwiic-oled-score-display)

### Final Project Photographs

**#TODO:** Insert photographs of the front, rear, enclosure interior, moving mechanism, scoring sensor placement, electronics, and completed assembly.

### Final Demonstration Video

**#TODO:** Insert a link to the final demonstration video showing the complete gameplay experience.

### Known Limitations

- A single reflective sensor detects nearby objects, so a rim bounce, near miss, or hand can cause a false event. A clean shot can also pass outside the sensing area.
- The mechanism's repeatability with the hoop and backboard attached remains unmeasured. Servo limits depend on the assembled carriage.
- The web game runs one session at a time. Loaded hoop travel and scoring accuracy still need to be tested together.
- The scoreboard and sensor startup are verified. Accuracy on physical shots and full moving-hoop integration are still unverified.

## 14. Replication Guide and Project Files

### Hardware Assembly

1. Cut or mock up the side panels, base, and back using the dimensions in §7.1. Use a test joint to fit the actual sheet thickness and cutter kerf. Record the cutter settings and material used for the build.
2. Dry-fit the enclosure and mount the horizontal guide square to its back panel. Fit the carriage and check its travel by hand.
3. Fit a matching rack and pinion. Fasten the pinion to the selected servo hub and adjust the rack so it meshes through the usable travel. Calibrate the loaded travel limits as described in §8.1.
4. Attach the hoop and backboard with the rear supports. Select fastener lengths from the actual joint thickness and keep hardware clear of the carriage path.
5. Mount the APDS-9960 below the rim and aim it at the expected path of a made ball. Clear the rim and net from the sensor's direct view as much as possible. Leave enough cable slack for full travel and secure it clear of the gear.
6. Wire the sensor and controller with power off, following §8.5. Calibrate the sensor with the hoop empty, then test clean baskets and near misses before running a game.

The project archive lacks cut-ready files, shop-specific laser settings, exact fastener sizes, and final carriage tolerances. The steps above describe the assembly order and checks that can be reproduced from the available design.

### Software Installation

The score server uses Python 3.11 on a 64-bit Bookworm-based Pi. Install the arcade hardware drivers, OpenCV, and MQTT client from [requirements.txt](requirements.txt). Enable I²C on Raspberry Pi OS before running hardware mode. [Raspberry Pi configuration](https://www.raspberrypi.com/documentation/computers/configuration.html#i2c) · [Adafruit Python setup](https://learn.adafruit.com/adafruit-apds9960-breakout?view=all)

```bash
cd 'Final Project'
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

For the standalone motor test, use the disconnected or calibrated setup in §8.1. For the USB camera prototype, run `python camera_score_new.py` and select the device with `--device`. To publish events over MQTT, supply a broker with `--mqtt-host`. [Pi Servo pHAT](https://learn.sparkfun.com/tutorials/pi-servo-phat-v2-hookup-guide) · [Eclipse Paho](https://eclipse.dev/paho/index.php?page=clients/python/index.php)

### Running the Game

From `Final Project` on the Pi, keep the hoop clear and start the server in the prepared environment.

```bash
source .venv/bin/activate
python arcade_web.py
```

Open [http://localhost:8000](http://localhost:8000) on the Pi. For a phone or laptop on the same network, start with `python arcade_web.py --host 0.0.0.0`, then open `http://<pi-ip>:8000` on that device. Run one APDS-9960 reader and one motor controller at a time. If the sensor disconnects or moves, restart the server to recalibrate. Run `python arcade_web.py --help` for options such as `--gain` and `--trigger-delta`.

### Speaker and Voice Cues

For the laptop speaker setup we used, start the server with `python arcade_web.py --browser-audio` and open the scoreboard on the laptop.

The Pi plays countdowns, horns, and basket chimes through its default audio output using `aplay`, the same player used in Lab 3. Select the USB speaker as the Pi's default output. Audio stays on the Pi when someone starts a round from a phone or laptop. Use `--speaker` to require `aplay` or `--browser-audio` to play through the device running the browser. On systems without `aplay`, the browser plays the audio by default. Install `alsa-utils` if `aplay` is missing on the Pi. [Raspberry Pi audio output setup](https://www.raspberrypi.com/documentation/computers/configuration.html#change-audio-output)

Run `python arcade_web.py --demo --oled 0.91` to try Pi audio and the OLED with the hoop idle. The bundled announcements use Lab 3's Piper Lessac voice. Playback uses the WAV files included with the project.

### Qwiic OLED Score Display

With the Pi and motor power off, plug a Qwiic cable from the OLED into the SparkFun Pi Servo pHAT's Qwiic connector. That connector supplies 3.3 V and uses the Pi's I²C bus. If your controller lacks a Qwiic port, use a Pi Qwiic adapter wired to the same 3.3 V, ground, SDA, and SCL pins listed in §8.5. [Pi Servo pHAT wiring](https://learn.sparkfun.com/tutorials/pi-servo-phat-v2-hookup-guide/hardware-overview)

Install the updated `requirements.txt` in the arcade virtual environment. Choose the flag for the model printed on your display. [SparkFun OLED Python driver](https://docs.sparkfun.com/qwiic_oled_base_py/)

| Display | Flag | Default I²C address |
| --- | --- | --- |
| Micro OLED, 64 × 48 | `--oled micro` | `0x3D` |
| 0.91-inch OLED, 128 × 32 | `--oled 0.91` | `0x3C` |
| 1.3-inch OLED, 128 × 64 | `--oled 1.3` | `0x3D` |

Hardware mode enables the 128 × 32 display by default and rotates it 180° to match its mount. The timer appears on the left and the basket count on the right. At time zero, the display holds the final score until the next round. Run with `--oled off` for browser-only play.

To test the 128 × 32 display with the hoop idle, run `python arcade_web.py --demo --oled 0.91`, start a round, and use **Simulate basket**. Use `--oled-address 0x3c` or `--oled-address 0x3d` if the board's address jumper was changed. The browser game continues if the OLED is unavailable, and the terminal reports the display error.

### Demo Mode and Leaderboard Files

For a hardware-free preview, run `python3 arcade_web.py --demo` and use **Simulate basket** during a round. Add `--duration 10` for a shorter trial. Demo mode uses the browser button and leaves the motor idle. Hardware and demo scores are saved separately in `arcade.sqlite3` and `arcade-demo.sqlite3`. To start a fresh leaderboard, stop the server and rename the corresponding SQLite file to retain a backup. The app creates a fresh database on restart. Use `--db` to separate scores from rounds of different lengths.

### Final File Links

| Resource | Repository location or status |
| --- | --- |
| Game server and browser assets | [arcade_web.py](arcade_web.py) · [index.html](web/index.html) · [arcade.css](web/arcade.css) · [arcade.js](web/arcade.js) |
| Proximity and servo control | [proxsensor.py](proxsensor.py) · [arcade_motor.py](arcade_motor.py) |
| Qwiic OLED scoreboard | [arcade_oled.py](arcade_oled.py) |
| Camera prototypes | [camera_score.py](camera_score.py) · [camera_score_diagonal.py](camera_score_diagonal.py) · [camera_score_new.py](camera_score_new.py) |
| Concept sketch and CAD studies | [Sliding-rod sketch](imgs/InitialDesignSlidingRod.png) · [Carriage studies](imgs/ProgressiveDesignsCarriage.png) · [Rail comparison](imgs/PreviousVSCurrentDesign.png) |
| Editable Fusion models, print meshes, and cut-ready files | Absent from the current archive |
| Wiring diagram and pinout | [Wiring and power](#85-wiring-and-power) |
| Technical and participant evidence | [Technical testing](#11-technical-testing) · [Participant results](#123-participant-results) |
| Demonstration video | #TODO |

## 15. Reflection

### Lessons Learned So Far

One of the primary lessons from mechanical prototyping is that individual components cannot be designed independently of the forces introduced by the complete assembly. Although a rack and pinion mechanism can provide linear movement, attaching the backboard and hoop changes the load distribution and can introduce alignment issues that interfere with movement.

The project also highlights the importance of considering sensor placement and the physical behavior of the object being detected. Detecting the presence of a basketball is not necessarily equivalent to detecting a successful basket, particularly when the hoop is moving.

### What We Would Do Differently

We would mock up the guide with the full hoop and backboard load earlier, then use that setup to measure clearances and servo endpoints before committing to the enclosure. We would also record a small labeled set of made shots, rim bounces, and misses during each sensing trial. That would make it easier to compare placement, threshold, and camera changes against the same criteria. Keeping the demo button independent of the hardware made it possible to verify timer and leaderboard behavior while the mechanism was still being developed.

### Future Improvements

Potential extensions include adjustable hoop speeds, multiple difficulty levels, improved scoring robustness, and additional visual or audio feedback. These are possible future features, not claims about the current system.

The highest priorities from the technical checks are measuring loaded travel, validating shot accuracy at several hoop positions, and running a complete physical round with outside participants. Those results can guide decisions about hoop speed controls, difficulty levels, and measuring how consistently the hoop moves during a round.

## 16. Team Contributions

Alex Yen and David Zhang are listed as the project team. The repository records work on the mechanical design, fabrication, scoring experiments, and browser game. An individual contribution breakdown and a completed course questionnaire are unavailable. [Course deliverables](../FinalProject.md)

## 17. References and Acknowledgments

- [Developing and Designing Interactive Devices](https://github.com/FAR-Lab/Developing-and-Designing-Interactive-Devices) and the [final project brief](../FinalProject.md).
- [SparkFun proximity sensor breakout](https://www.sparkfun.com/products/15177) and [Pi Servo pHAT hookup guide](https://learn.sparkfun.com/tutorials/pi-servo-phat-v2-hookup-guide).
- [Adafruit APDS-9960 breakout guide](https://learn.adafruit.com/adafruit-apds9960-breakout?view=all).
- [OpenCV HSV thresholding tutorial](https://docs.opencv.org/4.x/da/d97/tutorial_threshold_inRange.html), [Picamera2](https://github.com/raspberrypi/picamera2), and [Eclipse Paho MQTT for Python](https://eclipse.dev/paho/index.php?page=clients/python/index.php).
- [Autodesk Fusion sketch export documentation](https://help.autodesk.com/view/fusion360/ENU/?caas=caas%2Fsfdcarticles%2Fsfdcarticles%2FHow-to-Save-Sketch-as-DXF-in-Fusion-360.html) and [Fusion mesh export documentation](https://help.autodesk.com/view/fusion360/ENU/?caas=caas%2Fsfdcarticles%2Fsfdcarticles%2FHow-to-export-an-STL-file-from-Fusion-360.html).

AI assistance was used to implement and verify the browser scoreboard and to draft this README update from project records. The concept section references the archived sketches and CAD studies. The course rubric calls for initial conceptual sketches and notes to be created without AI assistance. [Course rubric](../FinalProject.md)
