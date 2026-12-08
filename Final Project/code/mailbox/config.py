"""Load mailbox.toml on top of the defaults below."""
from __future__ import annotations

import copy
import json
import os
import re
import tomllib
from pathlib import Path

DEFAULTS = {
    "box": {
        "name": "",             # shown on the dashboard; "" = this computer's hostname
        "role": "sender",       # "sender" | "receiver" | "both"
        "port": 8765,
        "token": "",            # shared secret; must be the same on both boxes
        "peer_url": "",         # the other box, e.g. "http://other-pi.local:8765"
        "armed": True,          # start letters on its own; the dashboard can switch this
        "trigger": "door",      # what starts a letter: "camera" (the letter detector) | "door" (sensor)
        "state_dir": "state",   # photos, outbox and inbox live here
    },
    "camera": {
        "capture_command": "rpicam-still -n -t 1500 --width 2028 --height 1520 -o {out}",
        "device": "",           # webcam the box keeps streaming (live view, photos, watching),
                                # e.g. "/dev/video0". "" = take photos with capture_command instead.
                                # On a receiving box with paper.watch: the camera on the printer
        "size": "1280x720",     # the detector and the exposure lock were tuned at 1280x720, 30 fps
        "fps": 30,
        "still": 2.0,           # camera trigger: seconds between a letter being seen and its photo,
                                # so it settles and the hand is gone (auto_dispense's DISPENSE_DELAY)
        "steady": 1.5,          # camera trigger: after that, seconds the letter's outline must stay
                                # the same before the photo: a hand still holding the card moves
        "card_fill": 0.85,      # ... and fill this much of its outline: a card alone is a solid
                                # rectangle, a card with a hand or arm attached is not
        "steady_max": 8.0,      # ... but take the photo anyway after this many seconds
        "watch_light": False,   # camera trigger: the light stays on (true) or off (false) the whole
                                # time; it never switches during a letter, which would look like one
        "lock_exposure": True,  # freeze the webcam's picture so the empty-box photo stays valid
        "exposure_ms": 24,      # manual exposure, gain and brightness while locked
        "gain": 0,
        "brightness": 5,
        "live_device": "",      # older name for `device`
        "setup_command": "",    # run before each photo and live view to set exposure etc., e.g.
                                # "v4l2-ctl -d /dev/video0 --set-ctrl=auto_exposure=3,gain=32"
        "settle": 1.0,          # seconds between the door closing and the photo
    },
    "detector": {               # camera trigger: the letter detector (mailbox/detector.py)
        "port": 8080,           # its page: select the slot, calibrate the empty box, flip the picture
        "diff_threshold": 18,   # grey levels a pixel must change by
        "min_area": 0.004,      # smallest change that counts, as a share of the frame
        "stable_frames": 3,     # looks in a row at the same thing before it is a letter
        "infer_fps": 10,        # looks a second
        "hold": 1.0,            # seconds a box stays on the page after the thing has gone
        "display_fps": 15,      # frame rate of the page's annotated view
        "quality": 80,          # JPEG quality of the page's annotated view
        "cooldown": 5.0,        # seconds after the trapdoor closes before a new letter is taken
        "max_aspect": 5.0,      # a change longer than this many times its width is not a letter
    },
    "paper": {                  # receiving box: a camera (camera.device) on the printer's paper exit
        "watch": False,         # true = the flag goes up when the camera sees the print coming out,
                                # and down once it has been taken out; false = up after printing,
                                # down with the dashboard's "Letter collected" button
        "port": 8081,           # its page: select the paper exit, calibrate with the paper torn off
        "diff_threshold": 18,   # grey levels a pixel must change by; lower it if the paper is
                                # about as bright as what is behind it
        "min_area": 0.001,      # changed pixels that count as paper, as a share of the frame. Any
                                # shape counts (the print curls), so select just the paper's exit
        "stable_frames": 3,     # looks in a row (a tenth of a second apart) before it counts
        "gone": 2.0,            # seconds the print must stay gone before the flag goes down
        "taken_below": 0.25,    # the print counts as gone once what is left at the printer is less
                                # than this share of the most paper seen (the torn edge stays behind)
        "relearn": True,        # learn the printer again each time a print is taken, so the new
                                # torn edge is not counted as paper next time
        "wait": 8.0,            # seconds after printing to wait for the paper to be seen; then the
                                # flag goes up anyway (and comes down with the dashboard button)
    },
    # Each part is simulated until it is given a real driver here. A simulated
    # part is operated from the dashboard.
    "door": {
        "sensor": "sim",        # "sim" | "gpio" (switch to GND, closed = door shut) | "proximity" | "light"
        "pin": 0,               # BCM pin, for "gpio"
        "threshold": 0,         # "proximity": below this = open. "light": above this = open
        "invert": False,        # swap open and closed
    },
    "led": {
        "driver": "sim",        # "sim" | "gpio" | "pca9685"
        "pin": 0,               # BCM pin, for "gpio"
        "channel": 0,           # servo-board channel, for "pca9685"
    },
    "trapdoor": {
        "driver": "sim",        # "sim" | "pca9685" | "gpio" | "remote" (servo wired to the other box)
        "pin": 0,
        "channel": 12,
        "closed_angle": 0,      # degrees on the servo HAT's scale: 0 = 1.0 ms, 90 = 2.0 ms pulse
        "open_angle": 40,
        "hold": 1.0,            # seconds the trapdoor stays open
        "speed": 200,           # degrees a second (one degree every 5 ms); 0 = jump straight there
        "auto": True,           # open by itself after a letter is sent
    },
    "flag": {
        "driver": "sim",        # "sim" | "pca9685" | "gpio" | "remote" (servo wired to the other box)
        "pin": 0,
        "channel": 0,           # port 0 on the servo HAT (the user checked, 2026-12-05)
        "down_angle": 0,
        "up_angle": 90,
        "speed": 0,             # degrees a second; 0 = jump straight there
        "auto": True,           # go up by itself when a letter prints, down when it is collected
    },
    "printer": {
        "transport": "rfcomm",  # rfcomm (Classic Bluetooth) | ble | dryrun
        "address": "",          # printer MAC, from `python -m mailbox.printer scan`
        "channel": 0,           # RFCOMM channel; 0 = try 1..6
        "ble_char": "",         # BLE write characteristic UUID; "" = auto-pick
        "width": 384,           # print head dots (48 mm at 203 dpi)
        "density": 25,          # 5 (light) .. 30 (dark); WalkPrint sends 25
        "rotate180": False,     # flip the print if it comes out upside down
        "feed_lines": 4,        # blank lines after the letter so it clears the slot
        "dryrun_dir": "dryrun",
        # optional pacing overrides: chunk_size (bytes), chunk_delay (seconds)
    },
    "letter": {
        "crop": "auto",         # "auto" | "none" | [left, top, right, bottom] as 0..1 fractions
        "rotate": 0,            # turn the camera photo clockwise first: 0, 90, 180 or 270
        "orientation": "auto",  # "auto" works out which way the writing reads (a best guess for
                                # upside down) | "keep" trusts the photo, after `rotate`, as upright
        "mirror": False,        # flip left-right, for webcams that deliver a mirrored picture
        "contrast": 22,         # how much darker than its surroundings a dot must be to count as ink;
                                # lower keeps fainter strokes, higher gives a cleaner page
        "trim": True,           # crop to the written area so it fills the paper width
        "sharpen": 150,         # strength of the sharpening that counters lens blur; 0 = off
        "shading": True,        # print grey areas (pencil shading, fills) as dot patterns
        "bolden": False,        # thicken strokes; turn on for faint pencil or very fine pen
        "min_ink": 0.002,       # below this fraction of black pixels the photo counts as blank
        "max_aspect": 2.5,      # a print longer than this many widths is not a card; don't send it
    },
}
OPTIONAL = {"printer": {"chunk_size", "chunk_delay"}}


def path_of(path: str | None = None) -> str:
    """The config file in use: the one given, else $MAILBOX_CONFIG, else mailbox.toml."""
    return path or os.environ.get("MAILBOX_CONFIG") or "mailbox.toml"


def load(path: str | None = None) -> dict:
    cfg = copy.deepcopy(DEFAULTS)
    path = path_of(path)
    if not Path(path).exists():
        return cfg
    with open(path, "rb") as f:
        user = tomllib.load(f)
    for section, values in user.items():
        if section not in cfg:
            raise ValueError(f"{path}: unknown section [{section}]")
        for key, value in values.items():
            if key not in cfg[section] and key not in OPTIONAL.get(section, ()):
                raise ValueError(f"{path}: unknown setting {section}.{key}")
            cfg[section][key] = value
    return cfg


def save_setting(path: str, section: str, key: str, value):
    """Set one value in mailbox.toml, keeping every other line and comment as it was."""
    if section not in DEFAULTS or key not in DEFAULTS[section]:
        raise ValueError(f"unknown setting {section}.{key}")
    file = Path(path)
    lines = file.read_text().splitlines(keepends=True) if file.exists() else []
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    setting = f"{key} = {json.dumps(value)}"
    start = next((i for i, line in enumerate(lines) if re.match(rf"\s*\[{section}\]", line)), None)
    if start is None:
        lines += ["\n", f"[{section}]\n", setting + "\n"]
    else:
        end = next((i for i in range(start + 1, len(lines)) if re.match(r"\s*\[", lines[i])), len(lines))
        for i in range(start + 1, end):
            found = re.match(rf"(\s*){key}\s*=\s*[^#\n]*?(\s*#.*)?$", lines[i].rstrip("\n"))
            if found:
                lines[i] = found.group(1) + setting + (found.group(2) or "") + "\n"
                break
        else:
            at = end
            while at > start + 1 and not lines[at - 1].strip():
                at -= 1
            lines.insert(at, setting + "\n")
    text = "".join(lines)
    if tomllib.loads(text)[section][key] != value:  # never write a file that would not read back
        raise ValueError(f"could not update {section}.{key} in {path}")
    spare = file.with_name(file.name + ".saving")
    spare.write_text(text)
    spare.replace(file)
