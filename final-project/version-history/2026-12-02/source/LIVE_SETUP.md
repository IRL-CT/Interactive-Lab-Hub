# Escape Together — real Challenge 2 connection

This build connects **Challenge 2 only** to both physical Pi controllers. The original
mock views for Challenges 1 and 3 remain available with `?mock=1`; camera recognition
and cross-player audio transfer are not connected yet. Camera/microphone USB detection
and local audio tests do not establish those game features.

## Start

Keep `sensor_server.py` running on **both** Pi devices, on port 8765.
Copy this folder to `/home/pi/escape-live` on Pi A (`10.56.129.216`).
In a third Mac Terminal window:

```sh
ssh pi@10.56.129.216
cd ~/escape-live
bash start_game.sh
```

Open the **two private player links** printed in the terminal. They work on one computer
in two browser windows or on two computers that can reach Pi A. Keep both windows open.
The links grant control of one player in this LAN demo. Share each only with its player.
Each server restart prints new links. Ports: HTTP 8080, game WebSocket 8766, sensors 8765.

## Calibrate each player's own devices

Position the joystick/object, click its **Capture** button, and keep it still during the automatic 0.5-second capture:

1. Release joystick → capture neutral.
2. Hold fully right → capture RIGHT (this determines sign and usable range).
3. Hold fully down → capture DOWN.
4. Remove colored objects → capture EMPTY background.
5. Present RED, YELLOW, BLUE at the chosen fixed distance/lighting → capture each.

Calibration requires three recent readings from the final 0.35 seconds of the capture, rejects unstable/dark/saturated samples and
color references that are too similar. Saved references are stored on Pi A in
`calibration.json`, using an atomic replacement. Recalibrate when illumination, mounting,
target material or sensor changes. Capturing a new neutral clears the saved direction
calibration. A browser refresh preserves the game and saved calibration.

Version 2 adds **Reset my COLORS** and **Reset ALL my calibration**. Each clears only
that player's selected references and saves the change to disk. Both restart the shared
challenge; the partner's calibration is kept. Reset cancels any pending capture so it
cannot restore an old sample. Raw joystick meters work immediately, even before colors
are calibrated. Direction previews work as each axis is calibrated. Direction calibration
also detects a joystick mounted at a 90-degree rotation; no wire changes are needed.
Capture progress, successful checkmarks, next-step prompts and red error messages are shown
on the page. A new neutral capture clears the two direction references deliberately.

The RGB classifier compares normalized channels to calibrated references, including the
empty background. It rejects distant matches. This is a simple fixed-lighting classifier,
not general color recognition: different uncalibrated materials may need new references.

## Play

After both players finish calibration, press **Start challenge** in either window.
A steers horizontally, B vertically. Scan the assigned colors for 0.3 seconds. Both scans
are needed to reveal each road. Release both sticks to neutral after a reveal, failure
or reconnect. Off-path movement returns to the last reached checkpoint, preserving
unlocked roads. At the exit, release both sticks for 0.5 seconds to finish.

The server owns collision, color confirmation, timers, checkpoints and snapshots. It uses
the provided `paper-maze-v1` geometry, samples each cubic at 100 steps and uses a 28-unit
centerline clearance. Shortcut: sampled centerline collision, revisit if the map geometry
or sharp-turn requirements change. Player links bind roles; fixed sensor endpoints bind
hardware to A/B. This is a trusted-LAN prototype, not a public internet deployment.
Pi WebSocket sensor ports provide read-only raw controls without authentication; keep
these ports on the trusted demo LAN. No camera frames or audio are transmitted by this build.

## Troubleshooting

- `Address already in use`: close the previous game server with Ctrl+C; sensor servers
  on 8765 should remain running.
- `Sensor B ... retrying`: confirm B's IP and that `sensor_server.py` is running there.
  Override with `bash start_game.sh --pi-b ws://NEW_IP:8765`.
- New Pi A IP: `bash start_game.sh --host NEW_IP`.
- Calibration says colors too similar: adjust illumination and distance, use larger solid
  matte color samples, and recalibrate empty and all colors under the same lighting.
- Browser cannot connect: test the printed URL from the Mac on the same dorm network.
  Dorm Wi-Fi client isolation/firewall rules can block LAN ports even when SSH works.

Validation: `python -m unittest discover -s tests -p 'live*.py' -v` and the original
Node regression tests. `node tests/live-ui.cjs` checks the actual client event handlers
with a DOM/WebSocket harness (not a visual browser). Twelve Python tests pass, including a real local HTTP/WebSocket
test with two simulated sensor servers, two player connections, calibration persistence,
color unlock and disconnect pause. All nine original Node regression files pass.
Browser launch could not run in the build environment because the Chromium executable
is missing. Real browser and physical joystick/color playtesting remain to be done locally.
Optional browser check when Playwright and a browser are available:
`ESCAPE_BROWSER_TEST=1 python -m unittest discover -s tests -p live_network.py -v`
(set `CHROMIUM_PATH` if using a system Chromium executable).

## Version 3 screen flow and automatic calibration

- **Setup:** click Begin calibration once. The page gives 1.8–3.8 seconds to prepare each
  joystick position or named color, then asks the server to sample for 0.5 seconds.
  A checkmark appears only after an accepted server snapshot includes that reference.
  Errors stop the sequence at that step; Retry resumes there. Pause/Continue is available.
  When the browser tab is hidden or the controller disconnects, automatic calibration
  pauses rather than capturing an unattended reference. Keep the active calibration page
  visible. Users still supply the named objects; this is automatic sampling, not automatic
  verification of an unknown object's true color before its reference is learned.
- **Challenge:** after both players are ready, click Start challenge. A small map sits
  above the dominant color task cards. A successful shared scan expands the map, announces
  the unlocked path for at least 0.65 seconds, and shows A's horizontal/B's vertical role.
  New checkpoints switch back to color search. Scan progress is server-supplied.
- **Success:** a server-confirmed COMPLETE snapshot opens a dedicated congratulations
  screen with paper confetti, a short seal animation and Play again.
- Reset and manual captures live in the collapsed Controller settings & diagnostics panel.
  Existing calibration.json remains untouched by installing the ZIP. Reset your calibration
  in that panel to try the new guided flow from the beginning.
- CSS and scripts have versioned asset URLs. Mock mode is unchanged; the additional screen
  styling is scoped to body.live-mode. Map geometry and SVG artwork remain intact.

Version 3 validation: thirteen Python tests (including real local WebSocket/HTTP integration),
all nine original Node regression files, automatic-calibration state tests and client screen
transition/event tests using a DOM/WebSocket harness. Actual visual browser rendering and
physical Pi playtesting remain local checks; the build environment has no Chromium binary.
