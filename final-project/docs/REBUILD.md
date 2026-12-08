# Rebuild Escape Together

[Back to the project README](../README.md)

## Parts for two stations

| Part | Per station | Total | Use |
| --- | ---: | ---: | --- |
| Raspberry Pi 5, microSD, and suitable USB-C supply | 1 set | 2 sets | Run the inputs and local software |
| USB webcam | 1 | 2 | Hand tracking for A; mouth tracking for B |
| USB microphone | 1 | 2 | Record clues; both people become speaker |
| USB speaker | 1 | 2 | Play the partner's recording |
| Qwiic joystick | 1 | 2 | Steering and symbol selection |
| Qwiic button with LED | 1 | 2 | Talk, listen, and confirm |
| APDS-9960 color/light sensor | 1 | 2 | Color for A; covered/uncovered light for B |
| Compatible I²C/Qwiic adapter and cables | As needed | Two sets | Connect the modules to each Pi |
| Browser screen | 1 | 2 | Separate A and B views |
| White cardboard, printed paper, adhesive, and mounting supports | As needed | Two shells | Hold and identify the controls |
| Solid red, yellow, and blue objects/samples | One shared set | One set | Calibration; yellow is the final maze target |

## Wiring and placement

With power disconnected, connect each station's joystick, button, and APDS-9960 to that Pi's I²C bus through the compatible adapter. Their addresses are `0x20`, `0x6F`, and `0x39`. The two Pis have separate buses and communicate over the network. Plug the camera, microphone, and speaker into their own Pi.

For a compatible directly wired breakout, verify its labels: 3.3 V power, common GND, SDA to GPIO2/physical pin 3, and SCL to GPIO3/physical pin 5. Use the adapter's documented wiring and 3.3 V-compatible signals.

Fit the hardware before gluing the shell. Support the joystick and button boards from underneath. Keep the sensor window clear, the camera aimed at the player, the microphone opening accessible, and the speaker outlet open. Leave room for Pi cooling, USB plugs, cables, and access through the back. The microphone in our setup plugs directly into the Pi, so its position needs to be planned with the Pi rather than moved independently to the front.

## Fabrication and editable artwork

| File | What it contains |
| --- | --- |
| [V8 cut sheet](../design/EscapeTogether-Phone-Enclosure-v8-mini/cutting/sheets/sheet_01.svg) | All six parts, nominally on a 600 × 400 mm sheet |
| [Individual SVG parts](../design/EscapeTogether-Phone-Enclosure-v8-mini/cutting/parts/) / [DXF parts](../design/EscapeTogether-Phone-Enclosure-v8-mini/cutting/dxf/) | Separate panel geometry |
| [Cutting dimensions](../design/EscapeTogether-Phone-Enclosure-v8-mini/cutting/manifest.json) | Nominal dimensions, panel outlines, holes, and fold positions |
| [Cutting generator](../design/EscapeTogether-Phone-Enclosure-v8-mini/source/build.py) | Editable dimensions and geometry used to generate the V8 files |
| [Compact Letter covering, three pages](../design/EscapeTogether-Print-Scaled-74p18/实物缩放74.18pct-Letter整面贴膜-紧凑3页.pdf) | Later measured-fit covering, already reduced to 74.18% |
| [Separate decoration elements](../design/EscapeTogether-Print-Scaled-74p18/实物缩放74.18pct-Letter独立元素.pdf) | Alternative to covering a whole panel |
| [Test-print outline](../design/EscapeTogether-Print-Scaled-74p18/先打印一页-135x133.52mm外框.pdf) | Check the reduced covering against the real shell first |
| [Decoration source](../design/EscapeTogether-Print-Scaled-74p18/source/) / [repacking script](../design/EscapeTogether-Print-Scaled-74p18/compact-source/compact_pdf.py) | Editable shapes, size records, and the three-page arrangement |

For the reduced decoration PDFs, choose **US Letter, Actual Size / 100%**. They are already scaled; do not apply 74.18% again. Cut the paper to the panel shape and trim the openings against the real box. The original cutting dimensions and the measured-fit decoration are different sizes, as explained in the enclosure section above.

Some preserved fabrication files contain Chinese labels. Their source geometry is unchanged. The Python print generators use ReportLab, the repacking script also uses pypdf, and the archived scripts reference macOS fonts. The finished PDFs can be printed without running those scripts.

The browser artwork is editable too: [index.html](../escape-together/frontend/index.html) contains SVG shapes, [level3-view.js](../escape-together/frontend/level3-view.js) draws the voice puzzle, and the CSS files in [frontend/](../escape-together/frontend/) control the layout. [machine-guide.js](../escape-together/frontend/machine-guide.js) adds the tutorial highlights over the archived console illustration. [map-geometry.json](../escape-together/map-geometry.json) is the shared source for the maze path; after editing it, run `node tools/build-map.cjs` from `escape-together/`.

## Software and network

Both Pis run `sensor_server.py` on port **8765**. Pi A also runs `game_server.py`, which serves the website on **8080** and game WebSocket on **8766**. Both browsers open Pi A's website. Pi B does not need a second game server.

The game server checks shared progress and sends each screen its own view. This keeps the two screens in agreement without sending the speaker's private card to the decoder. Camera tracking runs locally on each Pi with MediaPipe/OpenCV. Audio is recorded and played using ALSA tools.

1. Install **64-bit Raspberry Pi OS** on both Pis. Set up SSH and network access, then enable I²C in `sudo raspi-config` → Interface Options. The pair installer assumes the SSH username is `pi`.
2. On each Pi, install the system tools and check the connected devices:

```bash
sudo apt update
sudo apt install -y git curl python3-venv python3-pip i2c-tools alsa-utils libgl1 libglib2.0-0 libportaudio2
sudo i2cdetect -y 1
hostname -I
arecord -l
aplay -l
```

The sensor scan should include `20`, `39`, and `6f`. Additional adapter addresses are possible. Make sure both USB capture and playback devices appear. If the account lacks device access, add it to the `i2c`, `video`, and `audio` groups and log in again.

3. On a Mac/Linux computer that can SSH to both Pis, clone this repository and install the pair:

```bash
git clone --branch Fall2026 https://github.com/JindiChai/Interactive-Lab-Hub.git
cd Interactive-Lab-Hub/final-project/escape-together
bash deploy/setup_pair.sh <PI_A_IP> <PI_B_IP>
```

Replace the two angle-bracket placeholders with the actual IP addresses before running the last command. If your username is not `pi`, change it in `deploy/setup_pair.sh`, or run `deploy/install.sh` directly on each Pi under the correct account. Read the install scripts before running them.

The installer sets up the Python environment, dependencies, boot services, and update timer. Use [requirements-sensors.txt](../escape-together/requirements-sensors.txt) for the final game. The requirements file under `hardware-prototypes/` belongs to the earlier input tests.

On first camera use, model files download from the URLs in `camera_worker.py` and are cached in `~/.cache/escape-together/models/`. Allow time and internet access for that first download. The interface also requests the Chango font from Google Fonts, with system fallbacks if it cannot load.

4. Open `http://<PI_A_IP>:8080` on both screens. Finish the machine introduction, choose different players, and use **Start new game** or **Choose challenge**. Agree on the ready check together.

Our development addresses were A `10.56.129.216` and B `10.56.130.50`. They are local examples and may change. Both Pis must reach the sensor ports, and the screens must reach A on 8080 and 8766. Uploading the webpage to GitHub alone does not connect it to the physical controls.

## Calibration, restart, and common problems

- **Face:** save comfortable closed/open hand and mouth poses while tracking is stable. A's whole hand and B's mouth need to stay visible.
- **Maze:** saved references load automatically. If missing, the server makes an initial estimate. Use **Recalibrate** for a proper new set of samples when the room, object distance, or mounting changes. A samples background/red/yellow/blue; B samples bright/dark. Both also sample joystick neutral and direction.
- **Audio:** check `arecord -l`, `aplay -l`, volume, and the USB connections. Audio device numbers can change after reconnecting hardware.
- **Movement:** let the stick return to neutral between actions. Check the direction settings if the mounted stick moves the wrong way. Players do not need to press down on the joystick.
- **Connection:** check the current IPs and the sensor service on both Pis. Game progress and voice clips do not survive a game-server restart; calibration is stored separately.

On each Pi, inspect services with:

```bash
systemctl --user status escape-sensor.service --no-pager
```

On A, also check:

```bash
systemctl --user status escape-game.service --no-pager
journalctl --user -u escape-sensor -u escape-game -n 50 --no-pager
```

The managed checkout is in `~/.local/share/escape-together/repository/`; saved calibration is under `~/.local/share/escape-together/state/`. The updater checks for changes between games. Avoid restarting A during a round because that clears the current game and recordings.

## Code map

| File or folder | Purpose |
| --- | --- |
| [game_server.py](../escape-together/game_server.py) | Shared game state, website, calibration, maze, and ready checks |
| [sensor_server.py](../escape-together/sensor_server.py) | Pi inputs, button light, camera/audio commands |
| [face_challenge.py](../escape-together/face_challenge.py) | Camera-controlled face matching |
| [puzzle_game.py](../escape-together/puzzle_game.py) | Private clues, symbol lock, role swap, and button/joystick actions |
| [camera_feed.py](../escape-together/camera_feed.py), [camera_worker.py](../escape-together/camera_worker.py) | Camera process and hand/face tracking |
| [pi_audio.py](../escape-together/pi_audio.py), [audio_wav.py](../escape-together/audio_wav.py) | Recording, playback, and WAV handling |
| [frontend/](../escape-together/frontend/) | Player screens, guides, paper artwork, and mock controls |
| [deploy/](../escape-together/deploy/) | Installation and updates |
| [tests/](../escape-together/tests/) | Software regression tests |
| [SOURCE.json](../SOURCE.json), [design asset sources](../design/ASSET-SOURCES.json) | Source commit, imported file checksums, and design-file records |

The shared implementation was copied from [Sina's project repository](https://github.com/SinaL0123/Interactive-Lab-Hub/tree/Fall2026/final-project), at the commit recorded in `SOURCE.json`. The two installation-script URLs were changed to this repository. The earlier playable HTML is kept in `backup/` for reference and regression tests.
