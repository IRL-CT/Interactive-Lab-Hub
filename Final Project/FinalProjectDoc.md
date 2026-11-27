# Final Project: Interactive Basketball Arcade

**Course:** Developing and Designing Interactive Devices  
**Institution:** Cornell Tech  
**Semester:** Fall 2026  
**Team Members:** Alex Yen and David Zhang

## 1. Project Overview

Our final project is a miniature interactive basketball arcade game that introduces a moving hoop and automatic score detection to the traditional basketball shooting experience. Rather than shooting at a stationary target, players must adjust their timing and aim as the basketball hoop moves horizontally.

The system combines mechanical design, digital fabrication, computer vision, physical interaction, and embedded computing. A Raspberry Pi controls the movement of the hoop through a servo driven rack and pinion mechanism. The intended scoring system uses a camera to detect whether a basketball successfully passes through the hoop and updates the player's score automatically.

**#TODO:** Add a photograph of the completed arcade game.

**#TODO:** Add a link to the final demonstration video.

## 2. Motivation and User Experience

Traditional basketball arcade games typically involve shooting repeatedly at a stationary basket. We wanted to introduce an additional challenge by making the target dynamic and requiring players to adapt their shots to the movement of the hoop.

Our goal is to create an engaging physical game that is easy to understand but challenging to master. Combining a moving target with automatic scoring allows players to focus on playing rather than manually tracking their successful shots.

### Intended User Experience

1. The player initiates a game.
2. The basketball hoop begins moving horizontally.
3. The player attempts to shoot miniature basketballs into the moving hoop.
4. The scoring system detects successful baskets.
5. The player's score is updated automatically.
6. The game concludes and presents the player's final score.

**#TODO:** Describe the final game rules, start mechanism, game duration, scoring interface, difficulty settings, and feedback provided to players.

## 3. Initial Concept and Planning

### Initial Concept

The original concept was to build a miniature basketball arcade machine with a mechanically actuated hoop and a sensor based scoring system. The project was divided into three primary technical challenges:

- Designing a mechanical system capable of moving the basketball hoop horizontally.
- Detecting successful baskets reliably without counting missed shots or duplicate events.
- Integrating the mechanical and sensing systems into a cohesive interactive arcade enclosure.

### Project Timeline

The following timeline reflects the course milestones and our proposed development goals. Completion status should be updated as work progresses.

| Date | Development milestone | Status |
| --- | --- | --- |
| November 9 | Initial concept and project planning | #TODO |
| November 11 | Team formation and refinement of concept | #TODO |
| November 16 | Mechanical design and hardware prototyping | #TODO |
| November 18 | Motor control and scoring exploration | #TODO |
| November 19 to 30 | Fabrication, mechanical iteration, and system integration | In development |
| Week of December 1 | Functional checkoff | #TODO |
| December 1 to 6 | User testing, integration, and final refinements | #TODO |
| December 7 | Final presentation | #TODO |
| December 14 | Final documentation submission | #TODO |

### Fallback Plan

If the complete system cannot be integrated reliably, we propose prioritizing the core gameplay and developing the following alternatives:

- If continuous hoop movement is unreliable, restrict movement to a smaller range or alternate between fixed positions.
- If the rack and pinion mechanism cannot support the moving assembly, simplify the carriage or use an alternative mechanical linkage.
- If camera based scoring is unreliable, revisit proximity sensing or demonstrate scoring separately while refining detection.
- If advanced game features are incomplete, prioritize a basic playable game with hoop movement and automatic scoring.

**#TODO:** Confirm the fallback plan with the team and document any alternatives actually used.

## 4. Initial Sketches and Concept Exploration

**#TODO:** Insert original hand drawn sketches, brainstorming notes, and initial design concepts created by team members without AI assistance, as required by the project rubric.

Include original materials showing:

- Initial arcade enclosure design.
- Possible mechanisms for moving the hoop.
- Potential scoring sensor positions.
- Backboard and hoop attachment concepts.
- Alternative layouts and design decisions.

**#TODO:** Explain which concepts were rejected, why they were rejected, and how the final concept emerged from the original exploration.

## 5. System Architecture

The proposed system consists of two primary subsystems: mechanical actuation and automatic score detection. Both are coordinated by the Raspberry Pi.

```mermaid
flowchart TD
    A[Player starts game] --> B[Raspberry Pi 5]
    B --> C[Servo control via Pi Servo pHAT]
    C --> D[Servo motor]
    D --> E[Rack and pinion mechanism]
    E --> F[Horizontal hoop movement]
    G[Player shoots basketball] --> H[Camera]
    F --> H
    H --> I[Basket detection logic]
    I --> J[Score management]
    J --> K[Player feedback]
```

The diagram represents the intended architecture rather than a verified final implementation.

### Mechanical Subsystem

The mechanical subsystem converts the rotational motion of a servo motor into horizontal movement using a rack and pinion mechanism. A sliding rail supports and guides the backboard and hoop assembly as it moves across the arcade enclosure.

### Scoring Subsystem

The scoring subsystem is intended to process camera observations and identify basketballs that pass through the hoop. Successful detections are communicated to the game logic, which updates the score.

### Game Control Subsystem

The Raspberry Pi coordinates motor commands, scoring events, and the game state.

**#TODO:** Document the final software architecture, communication between subsystems, score display, and input controls.

## 6. Materials and Components

The following list includes components selected or considered during development. Final quantities and specifications must be verified against the assembled device.

| Component | Purpose | Status |
| --- | --- | --- |
| Raspberry Pi 5 | Main computing and game control | Selected |
| SparkFun Pi Servo pHAT | Servo control interface | Selected design component |
| MG996R servo motor | Mechanical actuation | Selected or prototyped; verify final motor |
| FITEC FS5106B servo | Alternative motor | Considered |
| Raspberry Pi camera | Camera based scoring | Selected approach; integration pending verification |
| APDS-9960 sensor | Alternative proximity sensing | Considered |
| SparkFun proximity sensor | Alternative basket detection | Considered |
| Rack and pinion | Convert rotation to linear movement | In development |
| Sliding rail and carriage | Guide horizontal hoop movement | In development |
| 3D printed hoop | Basketball target | Designed |
| Laser cut backboard and supports | Support hoop assembly | Designed |
| 3 mm sheet material | Arcade enclosure | Design specification |
| Miniature basketballs | Gameplay | #TODO |
| External servo power supply | Power actuation system | #TODO |
| Fasteners, wiring, and mounting hardware | Assembly | #TODO |
| Score display and game controls | Player interface | #TODO |

**#TODO:** Add quantities, final product links, material types, power ratings, and total project cost.

## 7. Mechanical Design and Fabrication

### 7.1 Arcade Enclosure

The arcade enclosure was designed using interlocking panels with finger joints. The sloped side panels create the general form of a miniature basketball arcade machine.

The enclosure design dimensions are:

| Panel | Dimensions | Quantity |
| --- | --- | --- |
| Side panels | 350 mm long, sloping from 260 mm to 60 mm in height | 2 |
| Back panel | 250 × 260 mm | 1 |
| Bottom panel | 250 × 350 mm | 1 |
| Material thickness | 3 mm | N/A |

These are design dimensions and should be checked against the final fabricated enclosure.

**#TODO:** Add enclosure CAD screenshots, laser cut SVG files, photographs, and assembly instructions.

### 7.2 Moving Hoop and Rail Mechanism

The basketball hoop and backboard are attached to a moving carriage within the rail assembly. A servo rotates a pinion gear that engages with a linear rack, allowing the attached hoop assembly to move horizontally.

The rail is intended to constrain the movement of the carriage and maintain alignment between the rack and pinion throughout the motion.

**#TODO:** Add the final CAD model, rail dimensions, carriage tolerances, movement range, and mounting details.

### 7.3 Rack and Pinion Design

The rack and pinion mechanism was designed using Fusion 360. Multiple gear and rack configurations were explored during development to accommodate the motor, mounting geometry, and required horizontal movement.

One later gear design was revised to use a 5.8 mm center bore instead of 6.2 mm and converted into a two dimensional SVG for laser cutting.

**#TODO:** Verify the final gear module, tooth count, pitch diameter, rack length, pressure angle, bore diameter, and compatible rack profile. Earlier gear prototypes should not be treated as interchangeable with the final design.

**#TODO:** Add CAD, STL, and SVG files for the final rack and pinion.

### 7.4 Basketball Hoop and Backboard

The hoop assembly combines a 3D designed hoop with a laser cut backboard. The backboard design includes a rectangular basketball target marking and two small rear support pieces intended to help mount the assembly.

A laser cut version of the backboard and supports was developed from the original 3D model.

**#TODO:** Add exact final dimensions, material, mounting instructions, and photographs of the assembled hoop.

## 8. Electronics and Software Development

### 8.1 Servo Motor Control

The Raspberry Pi and servo control board are intended to control the movement of the hoop. The motor rotates the pinion, which drives the rack and moves the carriage along the rail.

The control software should limit movement to the mechanically safe range and reverse direction before the carriage reaches its physical limits.

**#TODO:** Add the actual motor control implementation, servo channel, pulse width limits, movement timing, and calibration procedure.

### 8.2 Scoring Sensor Exploration

We considered three approaches for detecting successful baskets:

| Approach | Advantages | Challenges |
| --- | --- | --- |
| SparkFun proximity sensor | Simple distance based detection; compact | Limited sensing area and potential false detections |
| APDS-9960 sensor | Compact and capable of proximity sensing | Short sensing range and placement sensitivity |
| Raspberry Pi camera | Can potentially observe ball trajectory and hoop position | Requires image processing, calibration, and suitable lighting |

The camera approach was chosen for further development because it offers more spatial information than a single proximity sensor and may help distinguish successful baskets from nearby missed shots.

This choice is based on design considerations, not measured comparative accuracy.

### 8.3 Camera Based Basket Detection

We explored positioning the camera either beside or above the basketball hoop. Because the hoop moves horizontally, the detection system must account for changes in its position relative to the camera.

The proposed detection pipeline is:

1. Capture video frames from the camera.
2. Identify or track the basketball and the current hoop position.
3. Determine whether the ball crosses the hoop opening in the expected direction.
4. Validate the event to distinguish a successful shot from a missed shot or rim bounce.
5. Prevent duplicate counts from consecutive frames.
6. Update the player's score.

**#TODO:** Document the final camera position, detection algorithm, image processing libraries, frame rate, calibration, scoring validation rules, and actual implementation.

**#TODO:** Add annotated detection screenshots and measured accuracy.

### 8.4 Game Logic and Player Feedback

**#TODO:** Document the implemented game state, start and reset behavior, timer if applicable, scoring rules, visual or audio feedback, and score display.

### 8.5 Wiring and Power

**#TODO:** Add a final circuit diagram, GPIO or servo channel assignments, camera connection, power supply specifications, common ground connections where required, and safe startup and shutdown instructions.

## 9. Design Process and Iterations

### Iteration 1: Rail and Rack Alignment

During mechanical prototyping, we encountered an issue where attaching the backboard to the moving carriage caused the rail assembly to tilt forward. The added load and offset center of mass affected alignment, making it difficult for the pinion gear to drive the rack smoothly.

Potential improvements include reinforcing the rail supports, improving the carriage guidance, reducing the unsupported distance between the hoop and carriage, and maintaining consistent gear engagement throughout the movement.

**#TODO:** Document the actual solution implemented, before and after photographs, and results of repeated movement tests.

### Iteration 2: Backboard Fabrication and Support

We developed a laser cut version of the backboard and two rear support pieces from the original 3D design. This introduced an alternative fabrication approach and allowed us to explore how the backboard could be attached to the moving assembly.

**#TODO:** Explain the fabrication decision, compare the versions, and document whether the new supports improved alignment or structural stability.

### Iteration 3: Gear Bore Adjustment

A gear model with a 6.2 mm center bore was redesigned to use a 5.8 mm center bore. The revised gear was also converted to an SVG format suitable for laser cutting.

**#TODO:** Document the reason for the adjustment, fit testing, final mounting method, and whether the revised gear was used successfully.

### Iteration 4: Scoring Detection Approach

We explored both proximity sensors and camera based detection to address the challenge of distinguishing successful shots from missed shots. We also considered multiple camera positions to determine how best to observe the ball and the moving hoop.

**#TODO:** Include experimental comparisons, actual detection failures, final camera positioning, and changes made based on testing.

### Additional Iterations

**#TODO:** Add further mechanical, electrical, software, or interaction design iterations. For each iteration, document the problem, evidence, design change, and measured or observed outcome.

## 10. Functional Checkoff

The core technical interaction is that a player can shoot toward a moving basketball hoop and the system can automatically recognize a successful basket.

For the functional checkoff, we propose demonstrating the following:

- [ ] Raspberry Pi successfully controls the servo motor.
- [ ] Hoop moves horizontally without binding or losing gear engagement.
- [ ] Camera or selected sensor detects successful baskets.
- [ ] Missed shots do not incorrectly increase the score.
- [ ] A single basket produces only one scoring event.
- [ ] Hoop movement and scoring operate together during gameplay.
- [ ] A human participant can interact with the prototype.

**#TODO:** Record actual checkoff results, teaching team feedback, demonstration video, and remaining issues.

## 11. Technical Testing

Before conducting user testing, we plan to evaluate the reliability of the mechanical and scoring subsystems independently and together.

| Test | Proposed procedure | Result |
| --- | --- | --- |
| Movement reliability | Run repeated full range movement cycles | #TODO |
| Loaded movement | Test motion with backboard and hoop attached | #TODO |
| Successful shot detection | Compare recorded scores with manually verified baskets | #TODO |
| Missed shot rejection | Shoot near the hoop without making a basket | #TODO |
| Duplicate detection | Check whether one basket produces multiple counts | #TODO |
| Moving hoop detection | Test scoring at different hoop positions | #TODO |
| Integrated gameplay | Run a complete game with all subsystems operating | #TODO |

For scoring evaluation, record true positives (correctly detected baskets), false positives (incorrect scoring events), and false negatives (missed detections). Report precision and recall alongside the number of duplicate scoring events. Use manually observed or video verified shots as ground truth.

**#TODO:** Add sample sizes, test conditions, success criteria, raw observations, and final results.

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

1. Recruit real participants who were not involved in developing the device.
2. Introduce the arcade game using minimal instructions.
3. Observe each participant during a gameplay session.
4. Record successful baskets, scoring errors, usability problems, and participant reactions.
5. Ask participants to evaluate difficulty, enjoyment, and clarity of feedback.
6. Revise the prototype based on the observed problems.
7. Conduct a followup test to evaluate whether the changes improved the experience.

If feasible, compare a stationary hoop condition against a moving hoop condition to evaluate the contribution of the moving target to the gameplay experience.

**#TODO:** Confirm participant count, session length, testing environment, comparison conditions, consent for recording, and evaluation criteria.

### 12.3 Participant Results

| Participant | Shots attempted | Actual baskets | Detected baskets | Observations and feedback |
| --- | --- | --- | --- | --- |
| P1 | #TODO | #TODO | #TODO | #TODO |
| P2 | #TODO | #TODO | #TODO | #TODO |
| P3 | #TODO | #TODO | #TODO | #TODO |

**#TODO:** Add or remove rows to match the actual participants. Use anonymized identifiers.

### 12.4 Postgame Interview Questions

1. How easy was it to understand how the game worked?
2. How challenging was it to shoot at the moving hoop?
3. Did the movement make the game more enjoyable?
4. Did the displayed score accurately reflect your successful shots?
5. Was anything confusing or frustrating during gameplay?
6. What would you change to improve the game?
7. Would you want to play the game again? Why or why not?

### 12.5 Findings and User Driven Improvements

**#TODO:** Summarize recurring observations and participant feedback. Include actual evidence rather than anticipated findings.

| Observed issue | Supporting evidence | Design change | Followup testing result |
| --- | --- | --- | --- |
| #TODO | #TODO | #TODO | #TODO |
| #TODO | #TODO | #TODO | #TODO |

### 12.6 User Testing Video

**#TODO:** Add a video showing real participants interacting with the device, including successful interactions, observed problems, and improvements where possible. Obtain permission before publishing identifiable footage.

## 13. Final Design

**#TODO:** Describe the final completed device, its actual functionality, and any differences from the original concept.

### Final Project Photographs

**#TODO:** Insert photographs of the front, rear, enclosure interior, moving mechanism, camera placement, electronics, and completed assembly.

### Final Demonstration Video

**#TODO:** Insert a link to the final demonstration video showing the complete gameplay experience.

### Known Limitations

**#TODO:** Document remaining mechanical issues, scoring limitations, movement constraints, and any features that were not completed.

## 14. Replication Guide and Project Files

The final repository should contain all code, CAD models, fabrication files, circuit diagrams, and instructions needed to recreate the arcade game.

### Proposed Repository Structure

```text
FinalProject/
├── README.md
├── code/
│   ├── main.py
│   ├── motor_control.py
│   ├── score_detection.py
│   └── requirements.txt
├── design/
│   ├── cad/
│   ├── stl/
│   └── svg/
├── electronics/
│   └── wiring_diagram.png
├── images/
│   ├── sketches/
│   ├── prototypes/
│   └── final/
├── testing/
│   ├── test_plan.md
│   └── results.csv
└── videos/
```

This structure is a suggestion and does not represent verified existing files.

### Hardware Assembly

**#TODO:** Provide numbered assembly instructions, fabrication settings, mounting details, tolerances, fastener sizes, and wiring instructions.

### Software Installation

**#TODO:** Document the Raspberry Pi operating system, software dependencies, installation commands, configuration values, and camera setup.

### Running the Game

**#TODO:** Add the actual command used to launch the game, calibration instructions, gameplay controls, and troubleshooting steps.

### Final File Links

| Resource | Repository link |
| --- | --- |
| Source code | #TODO |
| Fusion 360 or editable CAD files | #TODO |
| 3D printing STL files | #TODO |
| Laser cutting SVG files | #TODO |
| Wiring diagram | #TODO |
| User testing data | #TODO |
| Demonstration video | #TODO |

## 15. Reflection

### Lessons Learned So Far

One of the primary lessons from mechanical prototyping is that individual components cannot be designed independently of the forces introduced by the complete assembly. Although a rack and pinion mechanism can provide linear movement, attaching the backboard and hoop changes the load distribution and can introduce alignment issues that interfere with movement.

The project also highlights the importance of considering sensor placement and the physical behavior of the object being detected. Detecting the presence of a basketball is not necessarily equivalent to detecting a successful basket, particularly when the hoop is moving.

**#TODO:** Team members should confirm and expand these preliminary reflections based on their own experiences.

### What We Would Do Differently

**#TODO:** Reflect on early design assumptions, fabrication decisions, component selection, testing practices, time management, and what the team wishes it had known at the beginning.

### Future Improvements

Potential extensions include adjustable hoop speeds, multiple difficulty levels, improved scoring robustness, and additional visual or audio feedback. These are possible future features, not claims about the current system.

**#TODO:** Prioritize improvements based on actual user feedback and final testing.

## 16. Team Contributions

| Area | Alex Yen | David Zhang |
| --- | --- | --- |
| Concept development | #TODO | #TODO |
| Mechanical and CAD design | #TODO | #TODO |
| Laser cutting and 3D printing | #TODO | #TODO |
| Electronics and motor control | #TODO | #TODO |
| Computer vision and scoring | #TODO | #TODO |
| Game software and integration | #TODO | #TODO |
| User testing | #TODO | #TODO |
| Documentation and presentation | #TODO | #TODO |

**#TODO:** Specify individual contributions accurately and complete the required group work distribution questionnaire.

## 17. References and Acknowledgments

- [Developing and Designing Interactive Devices](https://github.com/FAR-Lab/Developing-and-Designing-Interactive-Devices)
- [SparkFun Proximity Sensor Breakout](https://www.sparkfun.com/products/15177)
- [Adafruit APDS-9960 Sensor](https://www.adafruit.com/product/3595)

**#TODO:** Add relevant hardware documentation, software libraries, fabrication references, external code sources, and acknowledgments. Document AI assistance where required by course policy. Original conceptual sketches and notes must be created without AI assistance.
