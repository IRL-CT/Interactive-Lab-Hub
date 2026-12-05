# Escape Together — Revised Interaction Design and Functional Demonstrations

**Team:** Jindi Chai (jc3892) and Sina Liu (sl3733)  
**Updated:** December 5, 2026  
**Functional testing:** On December 4, our team tested all three revised challenges on the physical setup and confirmed that their interaction functions were working.

This page summarizes the changes we made following the Functional Check-off feedback and connects each revised interaction to its demonstration video. We would appreciate the opportunity to have this updated work considered for reassessment.

## What we changed

We understood the feedback as a need to make interaction with the body and physical surroundings central to the experience. We retained the two-player cooperative escape concept and redesigned the inputs and tasks across all three challenges.

| Challenge | Earlier plan | Revised interaction | Why cooperation is necessary |
| --- | --- | --- | --- |
| 1 — Face Calibration | Adjust a shared face with physical controllers. | A uses a camera-tracked hand gesture to control the eyes; B uses camera-tracked mouth opening to control the mouth. | Both must match their part of the same target expression at the same time. |
| 2 — Reveal and Navigate | Use two joystick axes to navigate a shared path. | A finds and scans colored objects; B changes the light reaching a sensor. Completing both tasks reveals the path, which they then navigate together. | Neither player can reveal the path alone; A controls horizontal movement and B controls vertical movement. |
| 3 — Describe and Decode | Exchange instructions and submit controller settings. | One player records a description of private visual clues using a microphone and physical button; the partner listens through a Pi speaker, interprets the clues, and enters a symbol code. | The players have different information and must communicate to solve the lock; they swap roles for the second round. |

## Demonstration videos

The three videos are linked below alongside a guide to the corresponding revised interaction. Each video is also linked directly under its challenge description.

| Demonstration | Video | Interaction sequence to look for |
| --- | --- | --- |
| Challenge 1 — Camera-based face matching | [Watch Level 01 demo](https://drive.google.com/file/d/1mr078OeYBXeStPmTRLa-mWrzfRJytQTQ/view?usp=drive_link) | A changes finger spacing → eyes respond; B opens/closes their mouth → mouth responds; both coordinate to match the target. |
| Challenge 2 — Environmental sensing and shared navigation | [Watch Level 02 demo](https://drive.google.com/file/d/1cH4r75Y2pPNw4Ljd9IzT7jYMzqusoBoX/view?usp=drive_link) | A presents a target-colored object; B uncovers or covers the light sensor; both tasks complete → path appears; both use their assigned joystick axes to move. |
| Challenge 3 — Recorded clues and symbol decoding | [Watch Level 03 demo](https://drive.google.com/file/d/1UJ8b4unrLdFs79X3wIqciEyLnslUMDQ4/view?usp=drive_link) | Speaker holds the button to record and releases to send; partner plays the recording, interprets the clue, and changes the symbol dials; a correct code opens the lock. |

### Challenge 1 — Face Calibration

**Demonstration:** [Level01-demo.mp4](https://drive.google.com/file/d/1mr078OeYBXeStPmTRLa-mWrzfRJytQTQ/view?usp=drive_link)

Player A shows a hand to the camera and changes the distance between the thumb and index finger. This continuously controls the shared face's eyes. Player B opens and closes their own mouth in front of the other camera to control the shared face's mouth.

After calibrating their comfortable closed and open poses, both players coordinate to match the target expression and hold it briefly. Both inputs must be tracked and match together for completion.

**Connection to the revision:** the players' bodies become the continuous input, replacing the earlier controller adjustments.

### Challenge 2 — Reveal and Navigate

**Demonstration:** [Level02-demo.mp4](https://drive.google.com/file/d/1cH4r75Y2pPNw4Ljd9IzT7jYMzqusoBoX/view?usp=drive_link)

The players interact with their surroundings before they can navigate:

| Round | Player A — color task | Player B — light task |
| --- | --- | --- |
| 1 | Present a red object to the color sensor. | Uncover or illuminate the sensor to produce a bright reading. |
| 2 | Present a yellow object to the color sensor. | Cover the sensor to produce a dark reading. |

The road is revealed only after both players complete their own task. They then steer one shared character: A controls horizontal movement and B controls vertical movement. Moving outside the path returns the character to a checkpoint.

**Connection to the revision:** finding physical objects and changing light conditions become necessary parts of the puzzle. The joystick remains a navigation tool within that larger interaction.

The earlier revised design proposed color tasks for both players. The current implementation uses color for A and relative brightness for B. It has two sensing rounds.

### Challenge 3 — Describe and Decode

**Demonstration:** [Level03-demo.mp4](https://drive.google.com/file/d/1UJ8b4unrLdFs79X3wIqciEyLnslUMDQ4/view?usp=drive_link)

The speaker sees a sequence of pictures and a bird indicating the reading direction. The decoder sees the interpretation rules and symbol lock. The speaker holds the separate physical button to record a description, then releases it to send the recording. The decoder plays the clip through their Pi's USB speaker, interprets the picture sequence and direction, and uses the joystick to choose the lock symbols.

A correct three-symbol code opens the lock after the decoder returns the joystick to neutral briefly. The separate button also supports confirmation. Players do not need to press down on the joystick. After the first lock, the players confirm the next round and exchange roles.

**Connection to the revision:** physical recording and playback carry information that the partner needs to solve the puzzle. Players perform the interpretation themselves; the system does not use speech recognition.

The earlier revised plan proposed joystick menus for recording. The current version uses hold-to-record and release-to-send on a separate button.

## Test result and scope

Our December 4 testing confirmed that the interaction functions of all three revised challenges were working on our physical setup. The linked demonstration videos accompany this team-reported result; the guide above explains the input-to-response sequence for each revised challenge.

This records functional testing of the revised challenges. It does not establish a separate study with outside participants or verification over the public internet. The current implementation connects two Pi stations and two browser views through a shared game server on a reachable local network.

## Plan and implementation references

- [Earlier project plan](../../PLAN.md): retained as the record of the controller-based concept before these revisions.
- [Current implementation and development notes](../../escape-together/README.md): camera input, environmental sensing, audio exchange, physical controls, and setup.
- [Game source](../../escape-together/): shared server, frontend, and Pi input programs.
- [Course Functional Check-off description](../../../FinalProject.md#what-we-mean-by-functional).

This page brings the revised three-challenge plan and the December 4 functional-testing update together for review. Earlier development notes describe the state at the time they were written.
