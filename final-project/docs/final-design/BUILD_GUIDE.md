# Physical console: components, assembly and reconstruction

[Return to the final archive](../../ARCHIVE.md)

The photographs below are the supplied final console references. Build two stations with the same control layout; label them A and B. Their software roles differ, even when their enclosures match.

![Front: camera above speaker grille; sensor and button left; joystick right](images/console-front.webp)

![Angled view of sloping deck and cardboard construction](images/console-angle.webp)

## Observed layout

- Cream cardboard side walls with dark green tree/mountain shapes, colored stripes and a phone motif.
- Forest-green sloped control deck. A black joystick sits in a mustard-yellow ring at right.
- At left, a rectangular yellow frame exposes the sensor window; a pink square below frames the turquoise physical push button.
- A raised upright/sloped rear section carries a perforated grille with a yellow border. A USB camera rests above it, facing the player.
- The front edge has a small striped rectangular detail with a lilac border.
- The supplied photographs show exterior placement. They do not reveal the exact internal mounting, microphone position, speaker wiring or original measured cut pattern; do not infer these from decoration alone.

## Parts for the final two-player build

| Item | Per station | Total | Notes |
| --- | ---: | ---: | --- |
| Raspberry Pi 5, microSD, suitable power supply | 1 | 2 | Use 64-bit Raspberry Pi OS; retain ventilation |
| USB webcam | 1 | 2 | Aim at A's hand / B's face |
| USB microphone | 1 | 2 | Both players become describer in Game 3 |
| USB speaker/output device | 1 | 2 | Both players become listener; ALSA must list output |
| SparkFun Qwiic joystick | 1 | 2 | I²C 0x20; mounting must withstand tilting |
| SparkFun Qwiic button with LED | 1 | 2 | I²C 0x6F; dedicated talk/confirm button |
| APDS-9960 color/light sensor | 1 | 2 | I²C 0x39; A uses color, B light |
| Pi-compatible I²C/Qwiic adapter, cables/hub | As needed | Two buses | Match actual connectors; use 3.3 V-compatible wiring |
| Browser/display | 1 | 2 | Can be two computers; separate A/B views are required |
| Corrugated cardboard, cream/green/color paper | As needed | Two enclosures | Reference photos define the visual pattern |
| Adhesive, supports, screws/standoffs as appropriate | As needed | Two enclosures | Exposed electronics must not touch conductive loose parts |
| Large red/yellow/blue samples | Shared or one set | At least one set at A | Stable matte samples simplify calibration |

A rotary encoder and VCNL4040 belong to earlier prototypes; they are not part of the final runtime's required inputs. A camera with an integrated microphone may appear in ALSA, but the audio code prefers the separate USB microphone where available.

## Wiring map

Power down before connecting modules. On **each Pi**, connect one joystick, one button and one APDS-9960 to the same local I²C bus through the appropriate adapter/cables. These three modules have different addresses and can share that bus. Do not connect the two Pis' I²C buses together. Inter-Pi data travels over the network.

For a manually wired compatible breakout (verify its pin labels): Pi 3.3 V → sensor/module 3.3 V, common ground → GND, GPIO2/SDA1 (physical pin 3) → SDA, GPIO3/SCL1 (physical pin 5) → SCL. Prefer the keyed Qwiic/STEMMA connector and the adapter's documented mapping. Do not substitute 5 V on a 3.3 V signal line.

USB camera, microphone and speaker connect to their own Pi. The Pi receives power from its own suitable USB-C supply. Check the bus with `sudo i2cdetect -y 1`: expected input addresses are `20`, `39`, `6f`, with possible additional adapter addresses. A button missing at `6f` cannot be controlled by the current sensor program without changing the configured address.

## Making the enclosure

**Dimension provenance:** no original measured cutting template or printable surface-art file was supplied. The dimensions below are a **suggested reconstruction**, not claimed measurements of the photographed build. Before cutting, measure your actual joystick board, sensor board, button, camera and Pi; enlarge the enclosure or adjust cutouts as needed. The preserved photographs, game artwork and tutorial illustration remain the actual final visual references.

One practical starting shell uses width 240 mm, depth 300 mm, front height 70 mm and rear height 170 mm. Reserve 60 mm of flat top depth at the rear. The remaining deck rises 100 mm over 240 mm of depth, so its face length is approximately 260 mm.

| Suggested panel | Size / shape before tabs |
| --- | --- |
| Base | 240 × 300 mm |
| Front | 240 × 70 mm |
| Back | 240 × 170 mm |
| Rear top | 240 × 60 mm |
| Sloping control deck | 240 × 260 mm |
| Two side walls | Side profile: front height 70 mm; rise to 170 mm over first 240 mm depth; rear 60 mm stays level |
| Joining tabs | Add approximately 15 mm where gluing, or use separate internal angle strips |

1. Make a paper/cardboard mock shell and dry-fit the electronics before gluing. Preserve an accessible removable panel for power, cables and SD card. The suggested shell is only a starting point; speaker/camera dimensions may require resizing.
2. Mark joystick on the right half of the deck and the sensor/button on the left, with the sensor above the button. Leave enough surrounding support for the full board, not only the exposed cap/window. Mark all openings using the actual components as templates.
3. Cut the joystick hole for its shaft/body travel while mounting its PCB beneath a reinforced deck. Do not rely on thin decorative paper for structural support. Tilting must not collapse the enclosure.
4. Mount the button below the sensor so a player can hold it without covering the sensing window. Keep its LED visible. Keep the sensor's viewing window clear of glue, tinted plastic and the player's resting hand.
5. Mount the Pi inside with standoffs/supports and ventilation. Route wires away from moving joystick parts; add cable strain relief. Keep camera/microphone cables out of the player's control area.
6. Add the raised grille section and a stable top camera support. Keep the camera lens unobstructed and angle it to the expected player position. Leave the microphone acoustically accessible and the speaker outlet unblocked; avoid enclosing them in solid cardboard.
7. Cover the shell with green/cream paper; add yellow, pink and lilac control frames, stripes and tree silhouettes following the photos. A perforated graphic/grille is decoration unless a real speaker outlet is located behind it.
8. Label A/B. Verify all raw inputs, both LED modes, camera tracking and USB audio before closing the enclosure. Calibrate only after final mounting and lighting are set.

## Software assets connected to physical design

[Console tutorial illustration](../../escape-together/frontend/assets/console-guide.webp) is the archived generated cartoon based on the supplied photographs. The matching SVG highlights/arrows and animation are editable in [machine-guide.js](../../escape-together/frontend/machine-guide.js). Each chapter highlights only the relevant controls. Short player instructions say “little window” and “blue button” so the user can identify the component without knowing its electronics model.

The operating instructions, exact bus addresses, install commands, tests and known limitations are in [ARCHIVE.md](../../ARCHIVE.md). This guide records enough to construct a functional replacement, while explicitly marking the missing original fabrication measurements rather than presenting proposed dimensions as historical fact.
