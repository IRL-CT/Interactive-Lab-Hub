# Escape Together — Final Design Archive

**Team:** Sina Liu (sl3733) and Jindi Chai (jc3892) · Cornell Tech, IDD · December 7, 2026

This is the entry point for assignment item 4: **“Archive of all code, design patterns, etc. used in the final design.”** It describes the final three-game implementation and how to rebuild it. Earlier lab prototypes and dated development notes are retained as history; use this guide for current setup.

[Download the final-project submission ZIP](EscapeTogether-Final.zip?raw=true) · [All final game source](escape-together/) · [Physical build guide and photographs](docs/final-design/BUILD_GUIDE.md) · [Demonstration videos](docs/functional-checkoff/README.md#demonstration-videos)

The ZIP contains this final-project archive, code, physical design references and historical project files. It excludes other labs, runtime calibration, recordings, dependency environments and the ZIP itself. After extraction, open `final-project/ARCHIVE.md`; the runnable game is `final-project/escape-together/`. All packaged text and code are English-only. No Render account or paid hosting is required to read or download this archive. Live play uses two physical Pi stations on a mutually reachable network, with Pi A hosting the website. A public cloud copy of the webpage alone cannot access the private Pi controllers.

![Front view of the physical console](docs/final-design/images/console-front.webp)

The ZIP is committed directly in `final-project/EscapeTogether-Final.zip`. Verify it with [the SHA-256 checksum](EscapeTogether-Final.zip.sha256). An internal `MANIFEST.sha256` records every packaged source file. Rebuild the archive with `python3 final-project/tools/build_submission_archive.py` after staging source changes in Git.

## 1. What you are rebuilding

Two players use matching handmade tabletop consoles and separate browser views. The game combines camera movements, objects/light in the surrounding space, shared joystick steering and recorded voice clues. Players receive different controls or information and must cooperate. They can choose any of the three games and restart together.

| Game | Player A | Player B | Completion |
| --- | --- | --- | --- |
| Face to face | Camera measures thumb–index spacing; controls one face feature | Camera measures mouth opening; controls the other feature | Match the original target face together for 1.2 seconds |
| Guide together | Find a yellow object; steer left/right | Cover the light window; steer up/down | Navigate to one checkpoint; complete a shared environmental task to reveal the rest; reach the exit |
| Picture & voice | First decodes the partner's private pictures; then describes | First describes private pictures; then decodes | Open two symbol locks, swapping jobs after the first |

Game 1 keeps only the original eye/mouth face match: A's finger spacing changes the eyes and B's mouth opening changes the mouth. Game 2 has one shared yellow/dark task, one recovery checkpoint and two navigation legs. The road from the start to the checkpoint is visible immediately. The remaining road is fog-covered. At the checkpoint, both players must finish their own task to disperse that fog. Movement response is 1.6× before the checkpoint and 3.2× after it, equally on both axes. The canonical artwork retains three connected curved road pieces and two original marker anchors for legacy mock tests; only the first marker is active/visible in live play, and no second scan occurs.

## 2. Parts, enclosure and connections

Use the [physical build guide](docs/final-design/BUILD_GUIDE.md) for the component inventory, bus addresses, assembly order, photo references and sizing method. The final build uses an **APDS-9960**, not the VCNL4040 mentioned in an earlier prototype dependency file. A rotary encoder was tested earlier but is not required by the final game. Players never need to press down on the joystick.

Per station: Raspberry Pi 5, suitable USB-C power supply, microSD with 64-bit Raspberry Pi OS, USB camera, USB microphone, USB speaker, Qwiic joystick (0x20), Qwiic button (0x6F), APDS-9960 sensor (0x39), I²C/Qwiic adapter and cables. Also supply two browser displays, cardboard, colored covering paper, adhesive, mounting supports and red/yellow/blue calibration objects.

## 3. Software and network map

| Runs where | Process / port | Responsibility |
| --- | --- | --- |
| Both Pis | `sensor_server.py` / TCP 8765 | Read joystick, button and APDS-9960; receive camera/audio/LED commands |
| Both Pis | `camera_worker.py` subprocess | Local MediaPipe landmark recognition and camera preview |
| Both Pis | ALSA `arecord`, `aplay`, `amixer` subprocesses | Record, play and adjust the USB audio devices |
| Pi A | `game_server.py` / HTTP 8080, WebSocket 8766 | Authoritative game rules, roles, calibration, shared readiness and snapshots |
| Two displays | Browser pages from Pi A | Show role-specific state, tutorial and actions; no authoritative answer checking |

Pi A connects to both sensor endpoints, including its own. Pi B does not run a second game server. Camera inference occurs on the Pis, not through browser camera permissions. Each player receives their own camera preview; the partner does not receive that preview. Recorded voice clips pass through the shared server and play through the listener's Pi speaker.

Example deployment addresses are A `10.56.129.216`, B `10.56.130.50`; they are local examples, not public links or permanent addresses. Substitute the addresses reported by `hostname -I` on your Pis. The Pis must reach each other on 8765; both browser machines must reach Pi A on 8080 and 8766. Separate physical locations require routed connectivity/VPN or equivalent network configuration; the current prototype does not configure internet traversal itself.

## 4. Build from a fresh OS

### Prepare each Pi

1. Install **64-bit Raspberry Pi OS**, configure a user account, Wi-Fi/Ethernet and SSH. The installer assumes SSH username `pi`; if different, edit `deploy/setup_pair.sh` or run `install.sh` directly under the correct account.
2. Enable I²C with `sudo raspi-config` → Interface Options → I2C. Reboot if requested.
3. With power disconnected, assemble the I²C connections and USB peripherals described in the build guide. Power up and run:

```bash
sudo apt update
sudo apt install -y git curl python3-venv python3-pip i2c-tools alsa-utils libgl1 libglib2.0-0 libportaudio2
sudo i2cdetect -y 1
hostname -I
arecord -l
aplay -l
```

The input bus should include `20`, `39`, `6f`; an adapter may expose additional addresses. Confirm USB capture/playback devices are listed. If this OS/account lacks access, add the user to the `i2c`, `video` and `audio` groups, then log out and back in:

```bash
sudo usermod -aG i2c,video,audio "$USER"
```

### Install the two stations

On a Mac/Linux computer with SSH access to both Pis:

```bash
git clone --branch Fall2026 https://github.com/SinaL0123/Interactive-Lab-Hub.git
cd Interactive-Lab-Hub/final-project/escape-together
bash deploy/setup_pair.sh 10.56.129.216 10.56.130.50
```

Replace both addresses first. This installs B, then A; enter the appropriate Pi password when asked. Read the scripts before executing them. The installer creates a virtual environment, installs `requirements-sensors.txt`, configures persistent systemd user services and enables boot startup. It needs package/model download access and sudo access for enabling linger.

Alternatively, run the installer on each Pi after cloning the repository:

```bash
# On Pi B, from the escape-together directory:
bash deploy/install.sh B 10.56.129.216 10.56.130.50

# On Pi A, from the escape-together directory:
bash deploy/install.sh A 10.56.129.216 10.56.130.50
```

Use **`escape-together/requirements-sensors.txt`** as the final Python dependency list. `final-project/requirements.txt` belongs to earlier hardware experiments. The final list pins MediaPipe and bounds WebSockets/OpenCV, but is not a complete transitive lockfile. On a successfully installed Pi, preserve an exact local environment record with `~/idd-hardware/.venv/bin/python -m pip freeze > requirements-installed.txt` if needed for that hardware/OS combination.

The camera worker downloads Google's hand/face landmark model on first use and caches it in `~/.cache/escape-together/models/`. The download URLs are recorded in `camera_worker.py`; model weights are not bundled in this archive. Allow extra time for this first download. Normal browser refreshes do not re-download the models.

### Installed locations

| Path | Contents |
| --- | --- |
| `~/.local/share/escape-together/repository/` | Managed Git checkout |
| `~/idd-hardware/.venv/` | Python environment |
| `~/.local/share/escape-together/state/` on A | Calibration files and runtime state directory |
| `~/.cache/escape-together/models/` on each Pi | Downloaded MediaPipe model files |
| `~/.config/systemd/user/` | Sensor/game/updater service definitions |

Both Pis run `escape-sensor.service`. Only A runs `escape-game.service`. The updater checks for changes between games; active play defers activation. Saved calibration lives outside the Git checkout. Game/round progress and voice recordings are in memory and do not survive a game-server restart. Do not publish a running server's private player tokens or recorded player audio.

## 5. First play and calibration

Open `http://<PI_A_IP>:8080` on both displays. Choose A on one and B on the other; the same role on two displays does not count as two ready players. Each role then sees exactly two main actions: **Start new game** and **Choose challenge**. Start new game resets the shared run to Game 1 after both players confirm. Choose challenge expands the three games. No Continue/Resume option is offered because game progress is not persisted across server restarts. The role lobby itself sends no game command.

The complete four-card machine introduction appears **only on the homepage**, before player selection becomes available. After finishing it, choose A or B, then Start new game or Choose challenge. Every game entry shows only that game's role-specific controller scene. Starting a new game does not repeat the complete machine introduction. Refreshing a gameplay page reopens only its current control scene; automatic redirects skip a scene already acknowledged during the same selection. **How to play** reopens the current game's scene. Returning to the homepage shows the full introduction there again. Tutorials never bypass the shared ready check.

### Game 1

A shows a whole hand, palm toward the camera, then saves comfortable pinched/spread poses. B saves closed/open mouth poses while facing the camera. Hold each pose still while saving. Both inputs must be tracked and near their target together until the progress bar fills. The first successful shared match completes Game 1; there are no additional faces. A dedicated celebration page matches Game 2, with Continue to Challenge 2 and Play again. Either action still requires both players to agree. Use comfortable ranges rather than exaggerated movements.

### Game 2

The game opens directly on the first visible road. Saved controller/color/light references load automatically. If references are missing, the server observes stable fresh joystick samples for a neutral estimate and fills an initial direction/color/light profile. This is a quick initial estimate, not learned color recognition or a full directional sweep; it does not display a calibration wizard. Use the explicit **Recalibrate** controls if the estimated profile or old lighting references do not work in the current room. Automatic setup never overwrites an explicitly requested recalibration.

After both players confirm entering, A steers left/right and B up/down toward the single checkpoint. The road beyond it and the exit remain behind fog. Reaching the checkpoint stops movement and opens the shared environmental task: A finds yellow and B covers the light window. One player finishing is not enough. When both succeed, the remaining fog fades and its paper clouds drift apart. Release both sticks, then continue along the revealed road to the exit. No second scan or checkpoint occurs. Wall collisions return to the latest checkpoint; release both sticks at the exit to finish.

**Recalibrate** is available under Controller settings & diagnostics at any time, and under Need a hand? during the sensing task. Only an explicit choice opens the calibration page. It pauses the game and preserves the position, first-road visibility, task progress and checkpoint; finish and resume, or cancel to restore the previous references. The detailed calibration samples remain neutral/right/down and background/red/yellow/blue for A, or neutral/right/down and bright/dark for B.

The sensor reads light reflected into its window; use a broad solid color at a consistent close distance. Do not assume it recognizes arbitrary materials under arbitrary lighting. **Need a hand?** contains a clearly manual per-player confirmation fallback and setup help; it cannot confirm the partner's task.

### Game 3

B starts as the describer, A as the code chooser. B describes the three private pictures and the bird's direction: **hold the separate blue button to talk, release to send**. A presses their blue button to listen through their own Pi speaker. A uses the picture key: bird right means keep the order; bird left means reverse it. Tilt left/right to focus a dial, up/down to change its symbol, then release. A matching code opens automatically after 0.5 seconds at neutral; the separate button can also confirm.

After the first lock, both confirm readiness and swap jobs. The system exchanges recorded audio; it does **not** use speech recognition to interpret the answer. Each player must interpret their partner's clues. Recordings have a 30-second safety limit.

### Button-light behavior and current repair

| State | Physical light | Action |
| --- | --- | --- |
| Describer's turn | Gentle pulse | Hold to record |
| Recording | Steady light | Keep holding; release to send |
| New partner message | Gentle pulse on listener | Press to listen |
| Listening | Pulse | Press to stop |
| Open first lock | Pulse | Press when ready for the next round |
| Paused/disconnected, no applicable action | Off | Follow the on-screen status |

The repair in code commit [`bdeb9e3`](https://github.com/SinaL0123/Interactive-Lab-Hub/commit/bdeb9e368aa6741497a70e2fd778070c24a66628) periodically reasserts LED commands every three seconds, retries after failed device writes, and prevents an unrelated sensor viewer disconnect from switching off the controller while another connection remains. It changes delivery reliability, not the game rules.

During troubleshooting, the team confirmed B's LED works in both direct steady and pulse tests. The running server also reported B as `speaker`, `buttonCue: pulse`, `pttAvailable: True`, unpaused. The repaired software passes simulated-controller tests; **end-to-end B light recovery in the actual game still needs verification after installing the repair**.

## 6. Updating an existing installation

Finish the current round first: restarting A clears current game/recording state. On **both Pis**:

```bash
git -C ~/.local/share/escape-together/repository pull --no-rebase --no-edit origin Fall2026
systemctl --user restart escape-sensor.service
```

Then on **Pi A only**:

```bash
systemctl --user restart escape-game.service
```

Refresh both browser pages. The merge-style pull preserves local committed documentation edits. If Git reports conflicts or uncommitted changes, stop and resolve them; do not force-reset over local work. On a clean checkout, a fast-forward pull is also sufficient.

## 7. Design patterns and editable assets

| Pattern / design decision | Implementation / editable source | Purpose |
| --- | --- | --- |
| One authoritative room | `game_server.py`, `face_challenge.py`, `puzzle_game.py` | Shared success, timers and collision cannot be decided separately by clients |
| Two-player ready barrier | `frontend/game-menu.js` + session proposals on server | One player's click cannot switch/restart the partner's game |
| Asymmetric cooperation | Private role snapshots and independent input mappings | Each player contributes information or control the other lacks |
| Progressive disclosure | `frontend/machine-guide.js`, `player-experience.css` | Meet the console, then learn only the current game's controls; technical help is collapsed |
| Physical/screen affordance mapping | Console illustration + exact SVG rings/arrows + LED cues | Identify the actual component and the next physical action |
| Fixed-screen layout | `frontend/screen-layout.css`, `screen-layout.js` | Fit the complete live surface; refit after resize and font arrival |
| Separate camera worker | `camera_feed.py`, `camera_worker.py` | Inference/model loading does not block the sensor reader |
| Neutral rearm and debounced button | `puzzle_game.py`, game input logic | Held input is not repeated unintentionally; joystick pressing is unnecessary |
| Single map geometry | `map-geometry.json`, `tools/build-map.cjs` | Artwork, generated browser data and server collision share the same path |
| Stale action rejection | Session version, round token, capture/play IDs | Old clicks/audio cannot alter a newer round |
| Graceful setup recovery | Calibration capture validation, explicit fallback and reconnect pause | Make errors visible without silently awarding success |

The camera game retains its original dark-green stage (`#124b49`), cream paper cards and colored decorations. Its completion layout shares the success component without applying the maze page's light background.

Visual style: forest green/cream paper surfaces with mustard, coral, mint and lilac accents; cut-paper shapes connect the handmade console to the webpage. The illustrated console is a generated raster based on team photographs; its labels, arrows and highlights are editable SVG/JavaScript overlays. The photo references are in this archive. Original exact box cut dimensions and original print-production artwork were **not supplied**; the build guide distinguishes observed design from suggested reconstruction measurements.

Asset locations:

- `frontend/index.html`: editable inline SVG faces, symbols and much of the UI artwork/styling.
- `frontend/assets/console-guide.webp`: archived machine tutorial illustration; no regeneration needed to run.
- `frontend/machine-guide.js`: animation sequence, role-specific instructions, component coordinates and SVG callouts.
- `frontend/map.svg`, `map-geometry.json`, `frontend/map-data.js`: path artwork and generated data. Run `node tools/build-map.cjs` from `escape-together/` after editing the canonical geometry, then run map regressions.
- CSS in `frontend/`: layout, paper styling, tutorial motion and responsive fitting. Reduced-motion preferences disable tutorial animation.
- Display font: Chango is requested through Google Fonts; system fallbacks remain available if offline. External package/model/font services are dependencies, not copied into the archive.
- Physical photographs and construction notes: `docs/final-design/`.

## 8. Code map

| File / directory in `escape-together/` | Purpose |
| --- | --- |
| `sensor_server.py` | I²C input, WebSocket sensor stream, physical button lights and audio command routing |
| `game_server.py` | HTTP/WebSocket host, maze, calibration, game selection and readiness |
| `face_challenge.py` | One shared camera-controlled face match |
| `puzzle_game.py` | Private picture clues, two voice/code rounds, physical button/stick actions |
| `pi_audio.py`, `audio_wav.py` | ALSA recording/playback and WAV handling |
| `camera_feed.py`, `camera_worker.py` | Supervised local camera inference |
| `frontend/welcome.html`, `lobby.html`, `lobby.js` | Player selection, then Start new game or Choose challenge; no saved-history resume |
| `frontend/app.js`, `state-adapter.js` | Render role-filtered server snapshots |
| `frontend/camera-live.js`, `live-connection.js`, `puzzle-live.js` | Live camera, maze and voice clients |
| `frontend/level3-view.js` | Picture key, secret pictures, code dials and role-specific actions |
| `deploy/install.sh`, `setup_pair.sh`, `auto_update.py` | Persistent two-Pi installation and safe update activation |
| `tests/` | Game, audio, input, browser and deployment regressions |
| `backup/`, `frontend/mock-*`, older dated documentation | Earlier prototype/mock history; not authoritative live behavior |

## 9. Validation and troubleshooting

From `escape-together/`, with final Python dependencies installed and Node available:

```bash
python -m unittest discover -s tests -p 'live*.py'
node --test tests/*.test.cjs
node tests/camera-ui.cjs
node tests/live-ui.cjs
node tests/puzzle-ui.cjs
```

The button repair passes **67 Python live tests**, including actual local WebSocket delivery to a simulated B controller, repeated unchanged pulse instructions and retry after a simulated bus error. Prior UI validation passed 11 Node regression files and 182 viewport/role/phase layouts, including delayed display-font loading. These test counts describe software simulation/browser coverage; they are not a claim of every physical peripheral being retested after the repair.

Optional real-browser checks require Playwright and Chromium:

```bash
npm install --no-save playwright
npx playwright install chromium
ESCAPE_SELECTION_BROWSER=1 CHROMIUM_PATH=/path/to/chromium python -m unittest discover -s tests -p live_selection.py
python -m http.server 8090 --directory frontend
# In a second terminal:
CHROMIUM_PATH=/path/to/chromium node tests/screen-layout.cjs http://127.0.0.1:8090
```

| Symptom | Check / recovery |
| --- | --- |
| Website unavailable | On A: `systemctl --user status escape-game.service --no-pager`; check A IP and port 8080 |
| Partner/controller disconnected | On both: `systemctl --user status escape-sensor.service --no-pager`; verify B address in A's service ExecStart and network reachability |
| No journal entries | This is not proof of success or failure. Inspect service status/ExecStart; stop the sensor service and run its exact Python command in the foreground for live output, then restart the service afterward |
| Camera won't load | Check USB video device, first model download, 64-bit OS and native libraries; keep face/hand clearly visible |
| Color/light won't match | Repeat the current attempt's guided setup with fixed lighting/distance; B needs a clear covered/uncovered contrast |
| B stick moves backward | B's horizontal reversal defaults to enabled for its inverted mount; vertical is unchanged. Recheck mounting and stick calibration |
| No audio | Check `arecord -l` / `aplay -l`; prefer USB capture/speaker devices; check volume and mute. B playback requests 100% volume |
| Button works but won't light in game | Confirm repaired sources on both Pis, restart both sensor services and A game; compare on-screen next-action hint with actual role; test constant/pulse LED directly with sensor service stopped |
| `(END)` blocks terminal | Press `q`; add `--no-pager` to systemctl/journalctl commands |
| Unicode error in terminal | Use ASCII-only diagnostic output or a working UTF-8 terminal locale |
| Layout appears stale | Force-refresh both browser pages; retain font-load/viewport fitting scripts |
| Cannot play from a public URL | The physical Pi endpoints are private LAN addresses; use the archive for review, or provide routed access for live hardware |

A final physical acceptance test should check: the single shared face match, automatic reuse of saved maze setup, navigation before the checkpoint, one shared scan at the checkpoint, animated fog dispersal, optional recalibration and both Game 1 success-page actions, B recording cue, hold/release audio, listener playback cue, role swap, reconnect, restart agreement and no required vertical scrolling. Record the actual results rather than assuming simulation proves physical success.

## 10. Development history and evidence

[Demonstration videos and revised interaction rationale](docs/functional-checkoff/README.md) document the earlier team-reported physical testing. [PLAN.md](PLAN.md) records the earlier concept. [Game README](escape-together/README.md) retains dated implementation notes; [LIVE_SETUP.md](escape-together/LIVE_SETUP.md) contains earlier Challenge-2-only instructions and is historical. This archive supersedes conflicting old instructions.

Entry regression coverage includes an existing maze session while a player reads the Game 1 tutorial: the old session cannot redirect the player before the new-game request is sent. Cancelling that entry returns home and does not change the shared game. Starting a new run from an already completed Game 1 resets the face rather than merely rejoining the completed screen. A new-game request also replaces any unfinished ready request from the old run, creates a new proposal ID, and clears the old votes; stale confirmations cannot enter Game 2. Unrelated old ready dialogs are suppressed while the new-game tutorial is open.

The Git history records the implementation and fixes. To preserve a fixed submission, use the commit-specific archive link supplied with this release rather than relying only on the moving `Fall2026` branch.
