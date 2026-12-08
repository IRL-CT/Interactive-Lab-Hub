# Final checkpoint targets: yellow and covered light

At the maze checkpoint, Player A presents a yellow object and Player B covers the
small light-sensing window with a hand. Yellow and dark must both be confirmed
before the remaining fog disperses. Red or an uncovered/bright sensor does not
satisfy the corresponding task. UI prompts, illustrated guides and game targets
use the same yellow/dark pair. Calibration still keeps all reference colors and
both bright/dark samples for accurate classification and optional recalibration.

# Tutorial placement: homepage introduction, then game-specific controls

The full four-card machine introduction is shown only on the homepage, before
Player A/B selection is enabled. Finishing it reveals the two player choices.
The role lobby still offers Start new game or Choose challenge. Game entry,
new game, in-game help and gameplay refresh show only the current game's control
scene. Complete onboarding is never inserted into those game-specific flows.
This is a frontend-only change; pull the source on Pi A and refresh the pages.
The original camera palette and shared ready-check behavior are retained.

# Fresh onboarding, stale-request recovery and original camera palette

Start new game always shows the complete machine introduction and starts Game 1
only after two fresh ready votes. It replaces unfinished requests from the previous
run; old proposal IDs/votes cannot redirect the player to Game 2. Manual browser
refresh also replays the introduction while retaining the running game. Automatic
in-game navigation still avoids repeating the basic introduction at every redirect.

The first game's original dark-green stage, cream cards and colorful paper decoration
are preserved. Sharing the success component no longer applies the maze background
to the camera page. Palette checks are included in browser layout regression tests.

# Player-first entry and new-game selection

The homepage now contains only Player A and Player B. Each opens a private role lobby
with Start new game and Choose challenge. New game uses a shared confirmation to reset
the run to Game 1, including when Game 1 was already completed. Choose challenge lists
all three games; the in-game navigation menu remains available. No progress-history
resume option is shown. The machine tutorial appears before entering a game.

Explicit entry stays on its requested game while the tutorial is open. Older shared
state can no longer redirect a Game 1 entrant to the previous maze before the selection
is submitted. Closing the entry tutorial returns home without changing the shared run.

# Final sequence and matching success screens

Game 1 ends on a celebration screen with Continue to Challenge 2 and Play again,
matching Game 2's paper styling. Both actions use the shared ready barrier.
Game 2 begins with the first road visible and the remaining roads under fog. Steer
to the single checkpoint, then A shows red and B shows light. Only both completing
their task triggers fog dispersal and opens the final road. No opening sensor task.

The opening calibration screen is removed. Existing references load automatically;
missing values receive an automatic initial profile from stable input/defaults.
This estimate may need adjustment for a particular mounting or room. Only explicitly
choosing Recalibrate shows the guided page; it preserves current game progress.

# Short final playthrough

Game 1 now ends after the original eye/mouth face match. Game 2 now has one shared
red/bright scan and one recovery checkpoint. All road artwork is revealed by that
one scan; the second legacy marker is hidden/inactive in live play. Movement is
1.6x before the checkpoint and 3.2x afterward. The three artwork pieces remain
unchanged for map geometry and legacy mock regression coverage.

Selecting/restarting Game 2 reuses saved color/light/stick references. After both
players agree and their controllers reconnect, the server starts automatically.
Missing references on a first installation still require setup; explicit Recalibrate
remains available and preserves the current game position/progress. Game 3 is unchanged.
The following dated notes describe earlier iterations; use ARCHIVE.md for current rules.

> **Current final-design archive:** [Rebuild Escape Together from scratch](../ARCHIVE.md). This README preserves implementation history; the archive guide supersedes conflicting older setup/status notes.

# Illustrated machine tutorial and button guidance

New players meet the physical console in four short animated cards before entering a
game. Every selected game has a role-specific illustrated control guide, also available
from **How to play**. The photo-based cartoon retains the real camera, left sensor
window and blue button, right joystick, and speaker grille. Animated SVG circles,
arrows and short labels identify only the controls used now. Ready checks include the
same guide; completing a tutorial never bypasses either player's confirmation.

Challenge 3 mirrors the next physical button action on screen. The Qwiic button pulses
when a player should record, listen, confirm or request a clue, and stays lit while
recording. First-message playback works from the physical button even when a dial has
focus. Re-recording resets the listener cue. Disconnection/pause disables cues. LED
commands are sent only when the mode changes, with graceful fallback for missing LEDs.

Player-facing copy is shorter; protocol phases and connection internals are removed
from the main play area, and audio/scan troubleshooting is under expandable help.
Game validation, role privacy, automatic matching and shared ready checks remain on
the server. Reduced-motion preferences disable tutorial animation.

Validation: 63 Python live tests; 11 Node regression files and camera/map/puzzle UI
checks; real-browser shared readiness and onboarding; 238 fitted-screen combinations
including late font loading. Devices are simulated: physical LED brightness, camera,
sensor and speaker behavior still need a two-Pi playtest.

This release changes both sensor and game processes. Between games, pull Fall2026 on
both Pis; restart escape-sensor.service on both and escape-game.service on Pi A, then
refresh both player pages. Restarting the game process clears the current round.

# Desktop decoder layout repair

Challenge 3's decoder now places the decoding chart and symbol lock side by side,
with audio status and action buttons below. The connection panel uses a narrower left
column and the game can use more desktop width. This applies to the decoder role on
either player after the round swap. Speaker controls and gameplay handlers are unchanged.

Viewport fitting reserves an edge gutter, measures overflowing content height, centers
inside the visible viewport including zoom/pan offsets, and refits when display fonts
finish loading. Asset version suffixes are bumped to refresh the updated layout.
Validation: 238 browser viewport/role/phase combinations from 390px to 1920px wide,
including the actual Chango font arriving after the first rendered decoder screen,
side-by-side geometry, visible controls and working symbol clicks; Node regressions pass.

Frontend-only update: pull `Fall2026` on Pi A and force-refresh both browser pages.
No game or sensor service restart is required for this layout change.

# Faster maze with fresh pre-game sensor calibration

Maze movement now uses **1.6× / 2.4× / 3.2×** response across its three segments.
The same multiplier applies to horizontal and vertical movement; diagonals remain
normalized. Movement checks sample the entire displacement to prevent fast inputs
from skipping through walls.

Each new maze attempt, explicit restart, and server startup clears old color/light
references and opens setup. A recaptures empty/red/yellow/blue; B recaptures bright/dark.
Saved joystick calibration and inversion settings are kept. Both players must complete
the fresh samples and then confirm readiness before starting. Refreshing during the
same attempt, returning to a collision checkpoint, and resuming after mid-game
recalibration do not create a new attempt or discard current progress.

Update Pi A's managed checkout and restart `escape-game.service`, then refresh both
browser pages. Pi B's sensor process needs no new update. Validation: 61 Python live
tests, Node regressions and two actual browser sessions complete fresh sensor capture,
start readiness, restart back to setup and another full calibration/start sequence.
Physical speed/detection still needs an on-device playthrough.

# Challenge 2: progressively sharper movement

The three maze segments use movement multipliers of **1.0×**, **1.4×**, and **1.8×**
after reaching zero, one, and two checkpoints. A small identical stick displacement
therefore moves farther on later segments, making overshooting the path easier. The
map caption shows the current path, difficulty and multiplier and reminds players to
use short, gentle pushes on later paths.

The scaling is applied only to the maze's movement step. Camera mapping, voice-puzzle
menus, joystick calibration/dead zone, axis direction and normalized diagonal movement
are unchanged. Neutral still stops immediately. Collisions still return to the latest
checkpoint and require neutral before moving again; the current segment's multiplier
is retained. Restart restores the first segment at 1.0×. Segment selection uses reached
checkpoints, independently of the two color/brightness scan rounds.

Update Pi A's managed `Fall2026` checkout, restart `escape-game.service` between games,
then refresh both browser pages. Pi B's sensor process needs no change for this release.
Validation: all 59 Python live tests, Node regressions, and browser layout checks. New
behavioral tests compare identical small pushes across all segments, verify normalized
diagonal motion and zero neutral drift, show the same near-wall input succeeds at 1.0×
and collides at 1.8×, and verify checkpoint transitions, collision recovery and reset.
Physical joystick difficulty still needs a local playthrough.

# Challenge 1: three cooperative faces

The camera challenge now contains three consecutive portraits:

| Round | Portrait | A: thumb/index pinch controls | B: mouth opening controls |
| --- | --- | --- | --- |
| 1 | The sleepy face | Eye openness | Mouth opening |
| 2 | The surprised face | Eyebrow height | Mouth width |
| 3 | The cheeky face | Head tilt | Smile curve |

Each portrait has its own target pair and color. Both inputs must match within the
existing tolerance and hold together for 1.2 seconds. The first two matches stop at a
round-complete screen; **Next face** starts the shared ready check, and only A + B's
confirmation advances. Finishing the third face unlocks the Challenge 2 link. Restart
returns to portrait one and retains the same two-point camera calibration.

The physical gestures remain the original pinch distance / mouth opening. Changing the
visual mapping does not require new camera models or a new Pi B sensor process. The
left camera panel, right face comparison and fixed-screen layout remain in place.
Update Pi A's managed `Fall2026` checkout and restart `escape-game.service`, then refresh
both player pages. No additional Pi B update is required for this release.

Validation: 55 Python live tests (three targets, fresh tracking, no automatic round skips,
shared ready checks, stale-round rejection, restart/calibration preservation and original
game regressions); all Node regressions; 180 browser viewport/role/phase combinations
including independent hand/mouth mappings in the new portraits and original levels 2/3.
The two-browser ready/cancel/restart flow still passes. Physical camera matching still
needs an on-device playthrough after updating.

# Completion buttons, Player B direction and speaker volume

Challenge 2 completion now displays two separated button-style actions: continue to
Challenge 3 and play again. The continue link has the same sizing, alignment and focus
style as the adjacent button and wraps cleanly in narrow windows.

Player B defaults to horizontal inversion to compensate for the reversed joystick
mount. Only the horizontal value changes: B's vertical steering and A's axes are kept.
A/B direction settings are independent, shown in controller diagnostics, and persisted
separately as `invertHorizontalA` / `invertHorizontalB`. Existing A-only settings files
retain A's setting and take the new B default.

On B's role assignment, its sensor process attempts to set USB speaker playback mixers
to 100%. B playback requests also carry `volume:100` and reapply this before playback.
The USB card is discovered rather than hardcoded; only playback volume/mute controls
are changed, with an explicit `playback` qualifier to preserve microphone gain. Fixed
volume USB devices or missing mixers can still play audio. A's volume is unchanged.

This release needs source updates on both Pis. On Pi A, pull the managed `Fall2026`
checkout and restart `escape-game.service`. On Pi B, pull the same checkout and restart
`escape-sensor.service`. Refresh both browser pages afterward. Direct access to the
physical Pis was unavailable during development; actual volume/direction need a local
playthrough. Tests: 54 Python live tests, all Node regressions, and the 144-case browser
layout regression including completion button styling/separation. Mixer tests check
100% on the selected USB playback card before playback without touching capture gain.

# Both players must be ready

Selecting a challenge, restarting it, starting the maze after calibration, and swapping
roles for the second voice round now require A and B to confirm the same ready check.
The proposer is marked ready; the partner sees **I’m ready**. The proposer sees
**You’re ready! Waiting for your partner to be ready.** Both player statuses are shown.
Neither the route nor the current game resets until both distinct players agree.

A pending ready check pauses matching, navigation and puzzle progress. Either player
can cancel and return to the current game. A disconnect clears that player's ready
status, so reconnecting requires confirmation again. Repeated clicks from one player
cannot count as two confirmations, and cancelled/older ready-check IDs are rejected.
The dedicated Qwiic button can still confirm the next voice round; microphone release
continues to stop recording while a ready check is open. Calibration is retained.
No game-progress persistence was added.

Update Pi A's managed `Fall2026` checkout, restart `escape-game.service`, then refresh
both browser pages. Pi B's sensor code is unchanged and needs no command for this update.
Validation: all existing Node regressions, 52 Python live tests (including real two-role
WebSocket readiness/cancellation/disconnect and voice-round transitions), two actual
browser sessions checking waiting/confirm/cancel flows, and 144 fixed-screen layouts.

# Shared challenge selection and in-game restart

The home page offers all three challenges and both player roles. Every live game has
**Choose challenge** and **Restart this challenge** buttons. Either player can propose a switch; after both confirm,
the server sends the selected challenge to both authenticated player screens. Switching
to another challenge starts it fresh. Selecting the already-active challenge or refreshing
a page keeps the current game. Restart resets the current challenge for both players:
face matching starts over, the maze returns to its starting point, and the voice puzzle
resets both locks and begins round one. Camera/controller calibration is retained.

Selection/restart commands include the last observed session version. Stale commands
and commands from an old challenge page are rejected. Switching or restarting stops
Pi recording/playback and invalidates pending captures, puzzle tokens and old audio.
Game progress is held in memory only; no new save/resume feature is implemented.
Existing camera, joystick and sensor setup requirements still apply to each challenge.

This release changes the game server. On Pi A (`sina-pi`), pull `Fall2026` in the managed
checkout, then run `systemctl --user restart escape-game.service` and refresh both player
pages. Restarting the service clears the currently running game, so apply between games.
Pi B's sensor service does not need a restart for this change.

Validation: all 52 Python live tests and existing Node regressions; two real browser
sessions against the live WebSocket server with simulated controllers exercise selection,
all three restarts, mid-game switching, synchronized roles and refresh without reset.
The 144-case fixed-screen browser regression still passes. Run the additional browser
flow with `ESCAPE_SELECTION_BROWSER=1 CHROMIUM_PATH=/path/to/chromium python -m unittest
discover -s tests -p 'live_selection.py'` (Playwright required).

# Fixed-screen game layout

Live challenges now fit one viewport without page scrolling. Challenge 1 places USB
camera calibration on the left and face matching on the right. Challenge 2 pairs scan
cards with the route thumbnail; Challenge 3 puts connection/audio tools beside the
puzzle. Short or narrow windows scale the complete board so controls stay reachable;
very narrow portrait screens therefore show smaller text. Mock/debug pages retain
normal document scrolling. Diagnostics are a dismissible overlay.

This changes presentation only. No server, sensor, camera processing, recording or
puzzle rules changed. On Pi A, update the managed checkout with
`git -C ~/.local/share/escape-together/repository pull --ff-only origin Fall2026`,
then refresh both player pages. No game-server restart is needed for this frontend update.

Validation: `node tests/screen-layout.cjs` against a local frontend server checks 144
viewport/role/phase combinations, scroll locking, visible controls, stable camera capture
positions, capture clicks, symbol edits, hold-to-talk/release and manual scan confirmation.
The test requires Playwright and Chromium (`CHROMIUM_PATH` can select the executable).
Existing Node regressions and 51 Python live tests pass. Physical Pi devices still need
a local playthrough after deployment.

# Third-challenge confirmation needs no joystick push switch

The joystick is only tilted: LEFT/RIGHT selects a dial/action, UP/DOWN changes a symbol.
Once the decoder's three symbols match the server's answer, center the joystick for
0.5 seconds and the lock opens automatically. Wrong symbols, stale inputs, a missing
partner or a tilted decoder stick never auto-unlock. Changing a symbol restarts the
matching timer. The UI shows matching progress in the existing progress bar.

The dedicated Qwiic button now has role-specific behavior:
- Speaker: hold to record, release to auto-send, as before.
- Decoder: press once to activate the focused command (Play, Request more or Submit).
  While focused on a dial, pressing the button submits the three filled dials.
- After the first lock opens: either player can press their dedicated button to confirm
  the next round and swap roles. Release before pressing again; held buttons never repeat
  or carry an action into the new role.

Physical joystick axial pressing is not required. The older DOWN-tilt hold remains an
optional command shortcut, and mouse controls remain available. A's saved horizontal
reversal, brightness/color tasks, Pi USB speakers and push-to-talk routing are unchanged.
This update affects only the shared server/frontend: update Pi A's checkout, restart
escape-game.service, then refresh both player pages. Saved hardware calibration is kept;
restarting the service begins a fresh game/puzzle.

Validation covers correct matching in both rounds, neutral/connection requirements,
wrong-code retention, standalone-button Play/Submit/next-round confirmation, button
rearm, and existing two-player/audio integration checks.

# Primary playback now comes from each Pi's USB speaker

The user's `aplay -l` output confirms both Pis expose UACDemoV1.0 USB playback at card 4,
separate from their capture devices. Primary webpage Play and the decoder's physical
joystick Play now send the recording to the requesting player's own Pi, where ALSA
`aplay` plays it through the UACDemo USB speaker. B records → A's Pi plays; after role
swap, A records → B's Pi plays. A speaker can also replay their sent clip on their own Pi.

The output is discovered on each playback, preferring UACDemo, then other USB outputs.
HDMI outputs are not selected as a fallback. The reported layout resolves to
`plughw:4,0` on both devices; indices are discovered rather than hardcoded.
Playback state/error acknowledgements include the round and request identity, so stale
or other-controller acknowledgements cannot change the current player's playback state.
A second Play press stops the active output. Restarting/swapping rounds stops Pi playback.
The page shows Starting, Playing with device name, Finished, Stopped or the ALSA error.

Browser sound permission is unnecessary for Pi playback. The native browser audio player,
computer Play and download are retained only inside the collapsed optional computer
playback panel. They are not automatically triggered by physical joystick playback.
The dedicated Qwiic-button recording / release-to-auto-send interaction is unchanged.

This update changes both controller and game processes, so run the pair installer once
and reopen the player links. Both physical USB speakers must be connected and powered.
Existing calibration and A's saved left/right reversal are retained; restarting processes
clears the current in-memory puzzle and recordings.

Validation includes the exact supplied HDMI/UACDemo device layout, USB-only selection,
valid WAV delivery to an ALSA subprocess, playback completion/stop/error paths, per-player
status identity, webpage Play routing, and real HTTP/WebSocket transport sending B's
recording to A's simulated controller. Actual audible output and speaker volume on the
physical devices remain local checks after deployment.

# Received and sent recordings now load into the visible audio player

On each new audio ID, both sender and decoder immediately bind the authenticated WAV
URL to the visible audio element, preload its duration, and show a direct play button.
The sender sees **Play my sent recording**; the partner sees **Play partner recording**.
A Download recording link is available for playback troubleshooting. The player's status
now replaces stale “previous recording cleared” text when a new message arrives.

Enable sound no longer replaces and clears an already received recording. The silent
unlock operation also cannot erase a new clip that arrives while that operation is pending.
Server-side joystick Play events continue to use the same player. Native audio controls
and direct play remain available without menu navigation or audio autoplay permission.
No recording, role, puzzle or microphone backend behavior is changed by this update.

This frontend-only fix can be applied on Pi A without restarting the game server:
`git -C ~/.local/share/escape-together/repository pull --ff-only origin Fall2026`.
Then refresh both third-challenge pages. Already-sent clips remain available while their
round and server process are still active. A normal full installer restart would clear
in-memory game/recording state, so it is unnecessary for this specific frontend update.

Validation: actual client script tested with received-clip binding before any Play event,
sender playback, direct Play, Enable sound preserving the loaded URL, role/round clearing,
and disconnect behavior. Physical speaker volume/browser playback still need local checking.

# Push-to-talk WAV compatibility fix

Captured WAV files are now normalized on the recording Pi before transfer and again
on receipt. The normalizer preserves actual PCM samples and regenerates WAV length
fields; it does not add audio or pad a short recording. This handles interrupted/streaming
recorders whose declared frame count is larger than the PCM bytes actually saved.
The previous sender checked the declared duration while the receiver rejected incomplete
header lengths, which could reject a usable capture only after it was sent.

Empty, shorter-than-0.1-second, odd-byte, non-mono/non-16-bit/non-16-kHz and over-30-second
recordings remain rejected. Rejection now displays the specific format/length/parser
reason beside the push-to-talk button rather than one generic “invalid or too short” message.
Dedicated-button press/release and automatic delivery behavior are unchanged.

Validation reproduces a stopped-recorder header/data-length mismatch, verifies exact
sample preservation and automatic delivery of the normalized clip, and retains real
HTTP/WebSocket audio, device-selection and early-release regression checks. The user's
specific physical capture has not been inspected, so this is a compatibility correction
and better diagnostic reporting, not a claim of confirmed hardware root cause.

# Third-challenge voice now uses dedicated-button push-to-talk

Hold the standalone Qwiic Button at I2C address `0x6F` while speaking into your Pi's USB
microphone. Release it to stop and automatically send the recording to your partner.
The partner chooses **Play**. Preview and manual Send are no longer required or shown.
The same interaction is available by holding the webpage's **Hold to talk** button.
This is the dedicated Qwiic button, not the joystick's direction or push switch.
Each speaker turn uses that player's own Pi button and microphone.

The radio displays Starting → Recording → Sending → Sent, with the current microphone
and any detailed error beside the hold button. Missing optional Qwiic hardware does not
stop joystick/color/brightness service; the page reports its absence and provides the
webpage hold control. Reconnects, round swaps and the initial button state require a
release before a fresh physical press can start another clip.

ALSA capture now prefers a standalone USB PnP/microphone input ahead of webcam audio.
For the user's reported B device list this chooses `plughw:3,0` (USB PnP Sound Device)
ahead of `plughw:2,0` (web cam 1080p). Device numbers are rediscovered, not hardcoded.
Failed devices are tried in priority order, and their actual ALSA errors are shown.
Release during discovery/startup is remembered and stops capture as soon as it starts;
it no longer leaves a recording running because the process was not ready on release.
The safety limit is 30 seconds; the captured WAV is automatically sent at that limit too.

Validation includes dedicated-button press/release and debouncing, no repeat while held,
automatic partner delivery, delayed microphone-ready messages after release, PnP device
priority using the user's exact two-device layout, early-release capture cancellation,
real HTTP/WebSocket auto-send/playback and role swap, and existing puzzle/camera/maze UI.
Real microphone capture still needs verification on the actual Pi hardware after updating.

# Challenge 3 is connected: pictures, voice and physical joysticks

After Challenge 2, both players click **Continue to Challenge 3**. Direct test links:
`http://10.56.129.216:8080/puzzle/A` and `/puzzle/B`. Finish or restart Challenge 2
before testing the third challenge directly. Use two browser windows, or two computers
on the same LAN. Existing joystick calibration and A's saved horizontal reversal apply.
If a joystick is uncalibrated, finish its setup via `/join/A` or `/join/B` first.

Round 1: B is the speaker; A is the decoder. The speaker alone receives the pictures
and bird direction. The decoder alone receives the mapping chart and password dials.
A left-facing bird reverses picture order. After a correct lock, choose Continue to
swap roles. Complete the second lock to finish. Wrong attempts keep the current dials.
The server validates actions, answers, roles and round tokens; old-round actions and
recordings cannot affect the next round. Browser reconnect preserves the running puzzle.
Restart both locks clears both rounds and audio while keeping hardware calibration.

Physical controls: LEFT/RIGHT changes focus. UP/DOWN cycles symbols on a dial.
For an action, hold DOWN for 0.8 seconds. Return the joystick to neutral between inputs.
Server-side joystick handling prevents duplicate inputs from multiple windows for one
role. Disconnecting either player or losing joystick data pauses both hardware menus.
Mouse buttons remain available for testing and use the same server validation.

Connect a USB microphone (or USB camera with microphone) to each Pi for the two speaker
turns. Recording uses ALSA `arecord`, auto-selects a listed USB capture device when possible,
and records mono 16 kHz WAV for at most 30 seconds. Hold the Qwiic button to record; release
to automatically send. The decoder chooses Play. Each recording is held in memory on Pi A;
temporary Pi capture files are removed. The decoder cannot fetch an unsent recording.
Role change/restart clears the previous clip. The new **Enable sound** button should be
clicked once on each browser window so joystick playback can start; native audio controls
remain usable if the browser blocks programmatic playback. Sound plays on the computer,
so no Pi speaker is required. This uses the existing trusted LAN model and HTTP player tokens.

The speaker can also describe clues directly while testing together. A missing/failed
microphone is reported as an error; it never fabricates an audio recording or silently
marks a recording sent. Physical capture and real browser sound on your exact Pi/mic
combination still require local testing.

Validation includes server role/answer checks, two rounds, joystick neutral/rearm/hold,
audio validation and role-filtered download, stale actions, missing microphone errors,
ALSA device selection with a simulated recorder, and real HTTP/WebSocket integration
with two simulated controllers through press → record → release → automatic send → playback → role swap.
Existing camera, brightness, navigation and mock UI regression checks are preserved.

# Challenge 2: A uses color, B uses brightness

B now calibrates only the joystick plus BRIGHT and DARK, with no RGB references required.
Existing B joystick calibration is kept, so the guided wizard skips straight to the two
new light references when possible. A's color calibration and saved left/right reversal
are retained. The standalone light test page remains available.

- Round 1: A scans RED; B uncovers/lights the sensor (BRIGHT).
- Round 2: A scans YELLOW; B covers the sensor (DARK).
- Both players must complete their own task before roads unlock. Steering roles remain
  A horizontal, B vertical. Both rounds and checkpoints are unchanged.

B uses its Clear channel, normalized between the saved dark and bright references.
At or above 70% is bright, at or below 30% is dark; the middle range is uncertain.
Matching requires 0.3 seconds of positive readings. Brief uncertain gaps are tolerated,
while stale data, opposite tasks and sustained gaps reset the hold. Saturated light is
rejected. Zero is accepted as a valid dark sample when the sensor data is fresh.

On B, click Begin/Continue calibration. Keep the sensor uncovered/lit during BRIGHT and
fully covered during DARK. Recalibration preserves active game progress; cancel restores
B's previous brightness references. Calibration is saved in the existing state directory.
New source activation restarts the running server and therefore starts a new game.

Validation: cooperative round tests, midrange/stale/saturated readings, zero-dark capture,
contrast validation, role-specific ready checks, recalibration/cancel and five-step B UI.
Physical brightness responsiveness was reported by the user; gameplay testing on the
actual devices remains necessary after deployment.

# Controller adjustments and B brightness test

Open `http://10.56.129.216:8080/light-test.html` to test the B controller's raw Clear
channel without changing its game mode. Default B is `10.56.130.50`; change the address
on the page if needed. This is relative brightness, not a calibrated lux measurement.
Hold each state steady, then capture two seconds each: uncovered, covered, uncovered again.
The result compares contrast, sample noise, saturation and repeatability. A passing result
is evidence for testing a bright/dark gameplay alternative, not a hardware guarantee.
Copy the report if further brightness tuning is needed. B brightness gameplay is enabled after the user reported a responsive physical test. A and B still must cooperate on navigation.

For A's reversed physical joystick mounting, open **Controller settings & diagnostics**
on A's live Challenge 2 page and click **Reverse left/right**. It takes effect immediately,
asks both sticks to return to neutral, and preserves position, checkpoints, unlocked roads,
color progress and calibration. The button shows the saved direction and can restore it.
Only A's horizontal output changes; B's axes and A's vertical output are unaffected.
The setting persists in `controller-settings.json`, separately from tracked source.

# Escape Together — browser entry and automatic Pi startup

The default entry now starts **Challenge 1: USB camera face matching**, followed by
**Challenge 2: color scanning and joystick navigation**. Challenge 3 remains a local
frontend simulation; audio transfer and live third-challenge multiplayer are not connected.

## Camera challenge (new)

Connect one USB camera to each Pi. Choose A and B on two screens from the home page.
A shows a whole hand to Pi A's camera; thumb/index distance controls both paper eyes.
B faces Pi B's camera; mouth opening controls the paper mouth. The page displays each
player's own camera preview and tracking status; it never sends their preview to the partner.
Inference runs on each Pi, so no browser camera permissions or HTTPS camera access is needed.

Hold the closed pose for one second and click **Capture closed**, then hold the open
pose for one second and click **Capture open**. A pinches/spreads thumb and index finger;
B closes/opens their mouth. After both finish calibration, match the shared target face
and hold together for 1.2 seconds. Both can then continue to Challenge 2. A missing player,
lost tracking or wrong pose resets the shared hold. Camera calibration is saved separately
as `camera-calibration.json`; color/joystick references are retained.

First update installs MediaPipe and OpenCV. First camera start downloads the hand/face
model from Google's model hosting into `~/.cache/escape-together/models/`. Allow internet
access and extra time for these one-time downloads. USB video devices are tried automatically.
If recognition does not start, the page shows a camera status; inspect
`journalctl --user -u escape-sensor -n 60 --no-pager` for details. A 64-bit Raspberry Pi OS
and Python 3.9+ are required by the inference wheel. Some minimal OS images may need
`sudo apt-get install libgl1 libglib2.0-0 libportaudio2` for native dependencies.

Color scanning now tolerates up to 0.18 seconds of uncertain classifications without
clearing accumulated progress; wrong known colors, stale sensors and longer gaps still
reset it. Matching still requires 0.3 seconds of positive readings, and both players must
finish their own target. Existing calibration remains valid.

Validation: 25 Python tests including real HTTP/WebSocket transport with two simulated
camera/sensor devices, calibration persistence, joint face completion, per-role preview
isolation and the transition to live Challenge 2. Existing frontend regression tests pass.
Physical USB capture and recognition performance on the two Pi devices still require
local testing. No claim of hardware verification is made by these simulated tests.

Teammates may test Challenge 3 independently on their own machine via `?mock=1&player=A`
or `player=B`. Use separate Git branches and pull requests for simultaneous code edits;
Git sync does not connect mock game sessions.

## Players

After the one-time controller installation, power on both Pi devices and open:

**http://10.56.129.216:8080**

Choose Player A on one screen and Player B on the other. The website automatically
connects to the game server and controllers. No SSH or terminal windows are needed to play.
Existing calibration is retained; the setup page guides new calibration when needed.

## One-time installation from the Mac

Both Pi devices must already be on the dorm Wi-Fi, with SSH and I2C enabled.
The defaults are A `10.56.129.216` and B `10.56.130.50`, user `pi` on both.
Run once in Mac Terminal; enter the two Pi passwords and sudo password if prompted:

```bash
curl -fsSL https://raw.githubusercontent.com/SinaL0123/Interactive-Lab-Hub/Fall2026/final-project/escape-together/deploy/setup_pair.sh | bash
```

The installer checks out this repository into each Pi's managed application folder,
installs Python dependencies, imports existing calibration, stops only known old manual
sensor/game processes, and installs persistent systemd user services. `loginctl enable-linger`
starts those services at boot even without SSH login. Existing project plans, hardware
proof-of-concept files and old working folders are retained.

After setup reports success, all SSH windows may be closed. The single browser URL is
the entry point. This is a LAN website hosted on Pi A, not GitHub Pages or a public cloud
backend. Campus Wi-Fi must allow the devices to reach each other. If DHCP changes either
Pi's IP, rerun setup_pair.sh with its new A/B IP arguments; this is not a fixed public domain.

## Git updates

Source lives on branch `Fall2026`, in `final-project/escape-together/`. The background
updater checks Git every 60 seconds. It never overwrites local tracked source edits and
only fast-forwards. Invalid Python syntax is rejected before activation. Dependency-file
changes are installed automatically. Source changes are applied when no one is in setup
and no game is running, or after the game reports completion. Active games and active
calibration defer updates; no ZIP download or scp is needed for subsequent releases.
The A updater obtains a local maintenance lock before activation. Automatic browser
reconnect uses stable role links stored outside Git. Pi B checks A's idle state before
updating its own controller process.

Runtime calibration and player keys live in `~/.local/share/escape-together/state/`,
separately from source. They are never committed or replaced by a Git update. Actual
live game progress remains in the running game server; an intentional Restart starts a
new game, while in-game recalibration preserves the current checkpoint and position.

## Developer checks

```bash
python -m unittest discover -s tests -p 'live*.py' -v
node tests/live-ui.cjs
node tests/calibration-flow.test.cjs
bash -n deploy/install.sh
bash -n deploy/setup_pair.sh
```

The tests use simulated devices and exercise real local HTTP/WebSocket connections,
role joins, maintenance protection, game behavior, and a real temporary Git remote for
automatic update validation. Service installation, boot behavior, physical hardware and
visual rendering still require checking on the actual Pi devices.

Service diagnostics (developer use only):

```bash
systemctl --user status escape-sensor escape-game escape-update.timer
journalctl --user -u escape-sensor -u escape-game -u escape-update -n 50 --no-pager
```

See [LIVE_SETUP.md](LIVE_SETUP.md) for gameplay and calibration details. Prior build notes:

---

# Escape Together — real Challenge 2, version 4

Version 4 adds two scan/steer rounds, in-game recalibration that preserves progress,
and an explicit per-player manual color confirmation fallback.

Version 3 introduced separate setup / challenge / success screens. Begin calibration
once, follow the timed prompts and hold each item or joystick position while it samples.
Only server-confirmed captures receive checkmarks. During color search the map is small;
after a shared unlock it expands and shows the player's steering direction. Completion
arrives from the server and opens a dedicated congratulations screen.

**Live two-Pi connection:** see `LIVE_SETUP.md`. Keep both sensor servers running,
then run `bash start_game.sh` on Pi A and open the two printed player links.
This connects Challenge 2 only; the original mock documentation follows below.

Open `frontend/index.html?mock=1&player=A` (or `player=B`) in a browser. Select **Challenge 3 · Voice** and `DESCRIBE_AND_DECODE`, then click **Apply snapshot**. The two mock windows are independent: no recording, audio transfer or multiplayer network exists.

## Test the two rounds in one mock window

Round 1: A is decoder; B is speaker. A sees the chart and three slots, B sees three picture icons and a left-facing bird. The mock-only **Simulate partner recording** button makes a recording available to the decoder. In the speaker view, use the simulated radio actions; preview before sending. Toggle **Simulate failed send** to try failure and retry. No microphone is accessed.

Use left/right arrow keys to move focus. On a lock slot, press up/down once and release to select the next/previous symbol; first up selects circle and first down selects star. On command items, hold down for 0.8 s and release before the next input. The visual progress bar shows the hold. Mouse clicks are also available in mock mode; clicking a slot cycles upward. The symbol IDs are circle, diamond, triangle, square, star.

For the provided mock first round, decode the speaker's left-reading picture paper; submit from the focused command after all slots are filled. Wrong submissions retain the slots. To test from the speaker side, **Simulate partner opening lock** supplies the other player's mock result. After the snapshot says the lock opened, click **Confirm next round** to deliver a mock round-change snapshot. Roles swap, inputs and mock audio reset. Repeat for the second lock. The simulation button is a test shortcut, not an actual partner or network. Selecting the round dropdown directly is also available for isolated UI tests but does not imply a previous lock was completed.

To inspect the first two challenges, use the existing mock panel. The prior map playtest remains available via `?mock=1&player=A&playtest=1`. `backup/original-playable.html` is retained. Prior Phase 0/1/2 and Paper Maze Playtest folders are untouched.

## Architecture

- `level3-view.js`: role-filtered presentation, mock keyboard focus and hold feedback; no puzzle fixture or answer validation.
- `joystick-menu.js`: focus, neutral rearm, axis dead zone/threshold and 800 ms hold logic; no hardware access.
- `mock-puzzle.js`: local test rounds, role projections, mock audio, mock answer validation and round state. It is loaded only when `mock=1` and is not secure or authoritative.
- `mock-provider.js` / `app.js`: existing snapshot flow with mock-only puzzle integration. In production, the UI accepts role-projected snapshots; actions are disabled until a real connection and input integration exist.
- `index.html`: editable inline SVG picture and geometric lock assets; no real audio or camera code.
- `map-geometry.json`: unchanged canonical `paper-maze-v1` geometry. Do not use old prototype coordinates for the server.

Run `node tests/phase3.test.cjs`, `node tests/phase3-ui.test.cjs`, `node tests/playtest-ui.test.cjs`, `node tests/playtest.test.cjs`, `node tests/map.test.cjs`, `node tests/phase2.test.cjs`, `node tests/phase1.test.cjs`, `node tests/phase0.test.cjs`, and `node tests/backup.test.cjs`.

Real microphone recording, upload, playback, physical controls, server role filtering, validation, cross-window synchronization and reconnect handling remain unimplemented. Browser visual/keyboard testing remains necessary. See `FRONTEND_BACKEND_HANDOFF.md` before connecting to Sina's backend.

## Challenge 3 visual update

Speaker and decoder presentation now use layered paper clue cards, a radio panel, illustrated decoding cards and independent lock dials. The editable SVG symbols, state provider, keyboard navigation and mock recording workflow remain separate. Symbol-change, hold, incorrect-answer and unlock feedback are visual only. This copy leaves the original Phase 3A folder intact.
