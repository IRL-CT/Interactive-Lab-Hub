"""Single-room LAN server for Escape Together Challenge 2. Run on Pi A."""
import argparse
from face_challenge import FaceChallenge
from puzzle_game import Puzzle
import asyncio
from collections import deque
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import secrets
import statistics
import subprocess
import threading
import time
from urllib.parse import parse_qs, urlencode, urlsplit

from websockets.asyncio.client import connect
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed, WebSocketException

ROOT = Path(__file__).resolve().parent
COLORS = ("red", "yellow", "blue", "empty")
TARGETS = ({"A": "yellow", "B": "dark"},)
UNLOCKS = ((1, 2),)
NAVIGATION_BASE_SPEED = 110
NAVIGATION_MULTIPLIERS = (1.6, 3.2)
NAVIGATION_DIFFICULTY = ('Easy', 'Hard')


def number(value, low, high):
    return type(value) in (int, float) and math.isfinite(value) and low <= value <= high


def chroma(raw):
    values = [raw[k] for k in ("r", "g", "b")]
    total = sum(values)
    if total < 6 or raw["clear"] < 3 or max(values) >= 65500:
        raise ValueError("Too dark or saturated. Adjust lighting, then capture again.")
    return [v / total for v in values]


def distance(a, b):
    return math.dist(a, b)


def direction_axis(config, direction):
    return max(("x", "y"), key=lambda axis: abs(config[direction][axis] - config["neutral"][axis]))


class Game:
    def __init__(self, geometry, calibration=None):
        self.invert_horizontal = False
        self.invert_horizontal_b = True
        self.geometry = geometry
        # Retain the curved artwork; only its first marker is a live recovery point.
        self.checkpoints = geometry["checkpoints"][:1]
        self.calibration = calibration if calibration is not None else {"A": {}, "B": {}}
        self.inputs = {p: None for p in "AB"}
        self.history = {p: deque(maxlen=40) for p in "AB"}
        self.views = {p: 0 for p in "AB"}
        self.capturing = {p: None for p in "AB"}
        self.calibration_epoch = {p: 0 for p in "AB"}
        self.recalibrating = {p: False for p in "AB"}
        self.calibration_backup = {p: None for p in "AB"}
        self.maintenance_until = 0.0
        self.paths = []
        for segment in geometry["segments"]:
            points, start = [tuple(segment["start"])], segment["start"]
            for curve in segment["curves"]:
                for i in range(1, 101):
                    t, u = i / 100, 1 - i / 100
                    points.append(tuple(u**3 * start[k] + 3*u*u*t*curve["c1"][k]
                                        + 3*u*t*t*curve["c2"][k] + t**3*curve["end"][k]
                                        for k in (0, 1)))
                start = curve["end"]
            self.paths.append(points)
        self.reset()

    def reset(self):
        for p in "AB":
            self.capturing[p] = None
            self.calibration_epoch[p] += 1
            if self.calibration_backup[p] is not None:
                self.calibration[p] = self.calibration_backup[p]
            self.calibration_backup[p] = None
            self.recalibrating[p] = False
        self.position = dict(self.geometry["start"])
        self.checkpoint, self.gate = 0, 0
        self.done, self.holds = {p: False for p in "AB"}, {p: 0.0 for p in "AB"}
        self.manual_confirmed = {p: False for p in "AB"}
        self.scan_misses = {p: 0.0 for p in "AB"}
        self.cleared, self.started = [0], False
        self.phase, self.notice, self.exit_hold = "NAVIGATE", "Guide the piece to the checkpoint together.", 0.0
        self.wait_neutral = True
        self.reveal_until = 0.0

    def prepare_navigation(self):
        """Reuse saved references; recalibration is an explicit player choice."""
        self.reset()
        self.notice = 'Using saved setup. Waiting for both players and their controllers.'

    def ingest(self, player, data, now):
        if not isinstance(data, dict) or data.get("type") != "hardware_input":
            raise ValueError("Invalid sensor envelope")
        seq = data.get("seq")
        if type(seq) is not int or seq < 0:
            raise ValueError("Invalid sequence")
        prior = self.inputs[player]
        if prior and seq <= prior["seq"]:
            return
        joy = data.get("joystick")
        if data.get("joystickValid") is not True or not isinstance(joy, dict) or any(
            not number(joy.get(k), 0, 1023) for k in ("x", "y")
        ):
            joy = None
        raw, age = data.get("colorRaw"), data.get("colorAgeMs")
        if (data.get("sensorValid") is not True or not number(age, 0, 499)
            or not isinstance(raw, dict) or any(not number(raw.get(k), 0, 65535)
                                                for k in ("r", "g", "b", "clear"))):
            raw, age = None, None
        sample = {"seq": seq, "time": now, "joystick": joy, "colorRaw": raw,
                  "colorTime": now - age / 1000 if age is not None else None,
                  "pttButton": data.get("pttButton") if type(data.get("pttButton")) is bool else None}
        self.inputs[player] = sample
        self.history[player].append(sample)

    def fresh(self, player, now):
        sample = self.inputs[player]
        return bool(sample and now - sample["time"] < 0.5 and sample["joystick"] is not None)

    def color_fresh(self, player, now):
        sample = self.inputs[player]
        return bool(sample and sample["colorTime"] is not None and now - sample["colorTime"] < 0.5)

    def capture(self, player, kind, now):
        if self.started and not self.recalibrating[player]:
            raise ValueError("Choose Recalibrate to pause and keep your game progress first.")
        if kind not in (*COLORS, "bright", "dark", "neutral", "right", "down"):
            raise ValueError("Unknown calibration step")
        if kind in ('bright', 'dark') and player != 'B':
            raise ValueError('Brightness calibration belongs to Player B.')
        field = "colorRaw" if kind in (*COLORS, 'bright', 'dark') else "joystick"
        samples = [s[field] for s in self.history[player]
                   if now - s["time"] < 0.35 and s[field] is not None
                   and (field != "colorRaw" or now - s["colorTime"] < 0.5)]
        if len(samples) < 3:
            raise ValueError("Not enough fresh samples. Check the Pi connection and try again.")
        config = self.calibration[player]
        if field == "joystick":
            value = {k: statistics.median(s[k] for s in samples) for k in ("x", "y")}
            if any(max(s[k] for s in samples) - min(s[k] for s in samples) > 80 for k in ("x", "y")):
                raise ValueError("Hold the joystick steady for one second.")
            if kind != "neutral":
                if "neutral" not in config:
                    raise ValueError("Capture neutral first.")
                axis = max(("x", "y"), key=lambda k: abs(value[k] - config["neutral"][k]))
                if abs(value[axis] - config["neutral"][axis]) < 150:
                    raise ValueError(f"Hold the joystick fully {kind}, then capture again.")
                other = "down" if kind == "right" else "right"
                if other in config and direction_axis(config, other) == axis:
                    raise ValueError(f"This movement uses the same axis as {other}. Push {kind} at a right angle to {other}.")
            if kind == "neutral":
                config.pop("right", None)
                config.pop("down", None)
        elif kind in ('bright', 'dark'):
            values = [s['clear'] for s in samples]
            value = statistics.median(values)
            if max(values) >= 65500:
                raise ValueError('Light is saturated. Move the lamp farther away and retry.')
            if max(values)-min(values) > max(5, value*.2):
                raise ValueError('Hold the lighting steady, then retry.')
            other = 'dark' if kind == 'bright' else 'bright'
            if other in config:
                bright = value if kind == 'bright' else config['bright']
                dark = value if kind == 'dark' else config['dark']
                if bright-dark < max(5, bright*.25):
                    raise ValueError('Bright and dark are too similar. Uncover/light the sensor for BRIGHT and fully cover it for DARK.')
        else:
            vectors = [chroma(s) for s in samples]
            value = [statistics.mean(v[k] for v in vectors) for k in range(3)]
            if max(distance(v, value) for v in vectors) > 0.08:
                raise ValueError("Color readings are unstable. Fix the distance and lighting.")
            for other in COLORS:
                if other != kind and other in config and distance(value, config[other]) < 0.025:
                    raise ValueError(f"Too similar to {other}. Adjust the object/lighting and retry.")
        config[kind] = value

    def reset_calibration(self, player, scope):
        if scope not in ("colors", "all"):
            raise ValueError("Unknown reset scope")
        if not self.recalibrating[player]:
            self.calibration_backup[player] = json.loads(json.dumps(self.calibration[player]))
        self.recalibrating[player] = True
        # Freeze play without touching position, gates, revealed roads or completed scans.
        self.capturing[player] = None
        self.calibration_epoch[player] += 1
        self.holds[player], self.exit_hold, self.wait_neutral = 0.0, 0.0, True
        if scope == "all":
            self.calibration[player].clear()
        else:
            for color in (*COLORS, "bright", "dark"):
                self.calibration[player].pop(color, None)
        self.history[player].clear()
        self.notice = f"Player {player} is recalibrating. Your progress is saved."

    def resume_calibration(self, player, now):
        if not self.recalibrating[player]:
            raise ValueError("No recalibration is in progress for your controller.")
        if self.capturing[player] or not self.ready(player) or not self.fresh(player, now):
            raise ValueError("Finish your calibration and reconnect your controller first.")
        self.recalibrating[player] = False
        self.calibration_backup[player] = None
        self.wait_neutral = True
        self.notice = f"Calibration saved. Continue from checkpoint {self.checkpoint}."

    def cancel_calibration(self, player):
        if not self.recalibrating[player] or self.calibration_backup[player] is None:
            raise ValueError("No saved calibration to restore.")
        self.calibration_epoch[player] += 1
        self.capturing[player] = None
        self.calibration[player] = self.calibration_backup[player]
        self.calibration_backup[player] = None
        self.recalibrating[player] = False
        self.wait_neutral = True
        self.notice = "Previous calibration restored. Your game progress is unchanged."

    def manual_confirm(self, player, gate, now):
        if (not self.started or self.phase != "COLOR_TASK" or type(gate) is not int
                or gate != self.gate or self.pause_reason(now) or any(self.capturing.values())):
            raise ValueError("Manual confirmation is available only for your current active color task.")
        if not self.done[player]:
            self.done[player], self.holds[player], self.manual_confirmed[player] = True, 0.3, True
            self.notice = f"Player {player} manually confirmed their target color."

    def ready(self, player):
        kinds = (*COLORS, 'neutral', 'right', 'down') if player == 'A' else ('bright', 'dark', 'neutral', 'right', 'down')
        if not all(k in self.calibration[player] for k in kinds):
            return False
        if player == 'B':
            cfg = self.calibration[player]
            return cfg['bright']-cfg['dark'] >= max(5, cfg['bright']*.25)
        return True

    def axes(self, player):
        sample, config = self.inputs[player], self.calibration[player]
        if not sample or not sample["joystick"] or "neutral" not in config:
            return (0.0, 0.0)
        values = []
        for direction in ("right", "down"):
            if direction not in config:
                values.append(0.0)
                continue
            axis = direction_axis(config, direction)
            delta = sample["joystick"][axis] - config["neutral"][axis]
            span = config[direction][axis] - config["neutral"][axis]
            value = max(-1, min(1, delta / span))
            values.append(0.0 if abs(value) < 0.18 else math.copysign(min(1, (abs(value)-0.18)/0.82), value))
        if (player == "A" and self.invert_horizontal) or (player == "B" and self.invert_horizontal_b):
            values[0] = -values[0]
        return tuple(values)

    def set_horizontal_inverted(self, player, enabled):
        if player not in ('A', 'B') or type(enabled) is not bool:
            raise ValueError('Choose a valid player and a boolean direction setting.')
        if player == 'A':
            self.invert_horizontal = enabled
        else:
            self.invert_horizontal_b = enabled
        self.wait_neutral = True

    def detected(self, player, now):
        if not self.ready(player) or not self.color_fresh(player, now):
            return None
        if player == 'B':
            cfg = self.calibration[player]
            clear = self.inputs[player]['colorRaw']['clear']
            if clear >= 65500:
                return None
            level = (clear-cfg['dark'])/(cfg['bright']-cfg['dark'])
            return 'bright' if level >= .7 else 'dark' if level <= .3 else None
        try:
            value = chroma(self.inputs[player]["colorRaw"])
        except ValueError:
            return None
        refs = self.calibration[player]
        best = min(COLORS, key=lambda c: distance(value, refs[c]))
        threshold = min(0.20, min(distance(refs[best], refs[c]) for c in COLORS if c != best) * 0.49)
        return best if best != "empty" and distance(value, refs[best]) <= threshold else None

    def automatic_setup(self, now):
        """Keep learned references; fill missing values without an opening wizard.

        Defaults are an initial profile, not learned object samples. Players can
        explicitly recalibrate when their mounting or room needs different values.
        """
        changed = False
        for player in 'AB':
            if self.recalibrating[player] or self.capturing[player] or not self.fresh(player,now) or not self.color_fresh(player,now):
                continue
            cfg = self.calibration[player]
            if not all(k in cfg for k in ('neutral','right','down')):
                samples = [sample['joystick'] for sample in self.history[player]
                           if now-sample['time']<=.35 and sample['joystick']]
                if len(samples)<3 or any(max(v[axis] for v in samples)-min(v[axis] for v in samples)>20 for axis in ('x','y')):
                    continue
                neutral = {axis:statistics.median(v[axis] for v in samples) for axis in ('x','y')}
                for key,value in {'neutral':neutral,
                    'right':{'x':min(1023,neutral['x']+400) if neutral['x']<800 else max(0,neutral['x']-400),'y':neutral['y']},
                    'down':{'x':neutral['x'],'y':max(0,neutral['y']-400) if neutral['y']>200 else min(1023,neutral['y']+400)}}.items():
                    if key not in cfg:cfg[key]=value;changed=True
            if player=='B' and not all(k in cfg for k in ('bright','dark')):
                cfg.update(bright=max(20,min(65000,self.inputs[player]['colorRaw']['clear'])),dark=0)
                changed=True
            defaults = {'red':[.8,.1,.1],'yellow':[.48,.48,.04],'blue':[.1,.1,.8],'empty':[1/3]*3} if player=='A' else {'bright':max(20,min(65000,self.inputs[player]['colorRaw']['clear'])),'dark':0}
            for key,value in defaults.items():
                if key not in cfg:cfg[key]=value;changed=True
        return changed

    def check_start(self, now):
        if self.updating(now):
            raise ValueError("Installing an update. Please wait a moment.")
        if self.started:
            raise ValueError("This game is already running. Use Resume after recalibrating.")
        if any(self.capturing.values()):
            raise ValueError("Wait for calibration capture to finish.")
        if not all(self.ready(p) and self.fresh(p, now) and self.color_fresh(p, now)
                   and self.views[p] for p in "AB"):
            raise ValueError("Both players must open their links and finish calibration with sensors connected.")

    def start(self, now):
        self.check_start(now)
        self.started = True
        self.notice = "Guide the piece to the checkpoint together."

    def inside(self, point, ids):
        clearance = self.geometry["pathWidth"] / 2 - self.geometry["playerRadius"]
        for idx in ids:
            for a, b in zip(self.paths[idx], self.paths[idx][1:]):
                dx, dy = b[0]-a[0], b[1]-a[1]
                den = dx*dx+dy*dy
                t = max(0, min(1, ((point[0]-a[0])*dx+(point[1]-a[1])*dy)/den)) if den else 0
                if math.hypot(point[0]-a[0]-t*dx, point[1]-a[1]-t*dy) <= clearance:
                    return True
        return False

    def pause_reason(self, now):
        if self.updating(now):
            return "Installing an update. Your controllers will reconnect automatically."
        if not self.started:
            return "Connecting controllers. Let go of both sticks."
        if any(self.recalibrating.values()):
            players = ", ".join(p for p in "AB" if self.recalibrating[p])
            return f"Player {players} recalibrating. Position, checkpoint and scan progress are saved."
        if not all(self.fresh(p, now) and self.views[p] for p in "AB"):
            return "Waiting for both players and fresh joystick data."
        return ""

    def updating(self, now):
        return now < self.maintenance_until

    def safe_to_update(self):
        return (((not self.started and not any(self.views.values())) or self.phase == "COMPLETE")
                and not any(self.capturing.values()) and not any(self.recalibrating.values()))

    def movement_multiplier(self):
        # Checkpoint count identifies the route segment, independently of color rounds.
        return NAVIGATION_MULTIPLIERS[min(self.checkpoint, len(NAVIGATION_MULTIPLIERS)-1)]

    def tick(self, dt, now):
        dt = max(0, min(0.05, dt))
        if self.pause_reason(now):
            self.holds = {p: 0.0 for p in "AB"}
            self.exit_hold, self.wait_neutral = 0.0, True
            return
        if self.phase == "COMPLETE":
            return
        x, y = self.axes("A")[0], self.axes("B")[1]
        neutral = all(self.axes(p) == (0.0, 0.0) for p in "AB")
        if self.phase == "COLOR_TASK":
            for p in "AB":
                if not self.done[p]:
                    matches = self.detected(p, now) == TARGETS[self.gate][p]
                    if matches:
                        self.scan_misses[p] = 0.0
                        self.holds[p] += dt
                    else:
                        self.scan_misses[p] += dt
                        # A brief uncertain reading freezes progress; a wrong color or stale
                        # sensor resets immediately. A long gap never completes a scan.
                        other = self.detected(p, now)
                        if other is not None or not self.color_fresh(p, now) or self.scan_misses[p] > 0.18:
                            self.holds[p] = 0.0
                    if self.holds[p] >= 0.3:
                        self.done[p] = True
            if all(self.done.values()):
                self.cleared = sorted(set(self.cleared).union(UNLOCKS[self.gate]))
                self.phase, self.wait_neutral = "REVEAL", True
                self.reveal_until = now + 0.65
                self.notice = "Path revealed! Return both joysticks to neutral."
            return
        if self.wait_neutral:
            if now < self.reveal_until:
                return
            if neutral:
                self.wait_neutral, self.phase = False, "NAVIGATE"
                self.notice = "A guides horizontally; B guides vertically."
            else:
                self.notice = "Release both joysticks to continue."
            return
        magnitude = max(1, math.hypot(x, y))
        speed = NAVIGATION_BASE_SPEED * self.movement_multiplier()
        candidate = (self.position["x"] + x/magnitude*speed*dt, self.position["y"] + y/magnitude*speed*dt)
        if x or y:
            # Check the whole movement, so higher speed cannot jump across a wall.
            travel = math.hypot(candidate[0]-self.position['x'], candidate[1]-self.position['y'])
            samples = max(1, math.ceil(travel/4))
            swept = [(self.position['x']+(candidate[0]-self.position['x'])*i/samples,
                      self.position['y']+(candidate[1]-self.position['y'])*i/samples)
                     for i in range(1,samples+1)]
            if all(self.inside(point, self.cleared) for point in swept):
                self.position = dict(zip(("x", "y"), candidate))
                self.notice = "A guides horizontally; B guides vertically."
            elif all(self.inside(point, range(len(self.paths))) for point in swept):
                self.notice = "Scan both colors to reveal the next path."
            else:
                self.position = dict(self.checkpoints[self.checkpoint-1]
                                     if self.checkpoint else self.geometry["start"])
                self.position.pop("id", None)
                self.phase, self.wait_neutral = "REVEAL", True
                self.exit_hold = 0.0
                self.notice = "Off the path! Back to checkpoint. Release both joysticks."
                return
        point = (self.position["x"], self.position["y"])
        if self.checkpoint < len(self.checkpoints) and self.checkpoint in self.cleared:
            target = self.checkpoints[self.checkpoint]
            if distance(point, (target["x"], target["y"])) <= 18:
                self.checkpoint += 1
                self.position = {'x':target['x'],'y':target['y']}
                self.gate = 0
                self.done,self.holds = {p:False for p in 'AB'},{p:0.0 for p in 'AB'}
                self.manual_confirmed = {p:False for p in 'AB'}
                self.scan_misses = {p:0.0 for p in 'AB'}
                self.phase,self.notice = 'COLOR_TASK','Checkpoint reached! Find yellow and cover the light window together.'
        target = self.geometry["exit"]
        if self.checkpoint == len(self.checkpoints) and len(self.paths)-1 in self.cleared and distance(point, (target["x"], target["y"])) <= 22 and neutral:
            self.exit_hold += dt
            self.notice = "Hold both joysticks at neutral to finish."
            if self.exit_hold >= 0.5:
                self.phase, self.notice = "COMPLETE", "Challenge 2 completed!"
        else:
            self.exit_hold = 0.0

    def snapshot(self, player, version, now):
        diagnostics = {}
        for p in "AB":
            sample = self.inputs[p]
            diagnostics[p] = {"online": self.fresh(p, now), "ready": self.ready(p),
                              "steps": list(self.calibration[p]), "axes": self.axes(p),
                              "capturing": self.capturing[p],
                              "recalibrating": self.recalibrating[p],
                              "invertHorizontal": self.invert_horizontal if p == "A" else self.invert_horizontal_b,
                              "sensingMode": "brightness" if p == "B" else "color",
                              "color": self.detected(p, now),
                              "colorRaw": sample["colorRaw"] if self.color_fresh(p, now) else None,
                              "joystick": sample["joystick"] if self.fresh(p, now) else None}
        reason = self.pause_reason(now)
        return {"stateVersion": version, "currentPlayer": player,
                "partnerConnected": bool(self.views["B" if player == "A" else "A"]),
                "connection": "connected", "level": 2, "phase": self.phase,
                "paused": bool(reason), "pauseReason": reason,
                "publicState": {"navigation": {"phase": self.phase, "gateIndex": self.gate,
                    "targets": TARGETS[self.gate], "gateCompleted": dict(self.done),
                    "colorRoundCount": len(TARGETS), "manualConfirmed": dict(self.manual_confirmed),
                    "segmentIndex":self.checkpoint, "segmentCount":len(NAVIGATION_MULTIPLIERS),
                    "checkpointCount":len(self.checkpoints),
                    "movementMultiplier":self.movement_multiplier(),
                    "difficulty":NAVIGATION_DIFFICULTY[min(self.checkpoint, len(NAVIGATION_DIFFICULTY)-1)],
                    "scanProgress": {p: min(1, self.holds[p] / 0.3) for p in "AB"},
                    "clearedSegments": list(self.cleared), "lastReachedCheckpoint": self.checkpoint,
                    "position": dict(self.position)}, "hardware": diagnostics,
                    "notice": self.notice, "started": self.started},
                "privateState": {"objective": "Guide horizontally." if player == "A" else "Guide vertically."}}


async def run(args):
    geometry = json.loads((ROOT / "map-geometry.json").read_text())
    state_dir = Path(os.environ.get("ESCAPE_STATE_DIR", str(ROOT)))
    state_dir.mkdir(parents=True, exist_ok=True)
    calibration_path = state_dir / "calibration.json"
    game = Game(geometry)
    puzzle = Puzzle()
    camera_views = {p:0 for p in "AB"}
    sensor_channels = {}
    light_modes = {p:None for p in 'AB'}
    light_sent = {p:float('-inf') for p in 'AB'}
    session = {"challenge": None, "version": 0, "proposal": None}
    proposal_serial = 0
    session_lock = asyncio.Lock()
    face_path = state_dir / 'camera-calibration.json'
    face = FaceChallenge()
    if face_path.exists():
        try:
            saved = json.loads(face_path.read_text())
            for p in 'AB':
                cfg = saved.get(p, {})
                if isinstance(cfg, dict) and all(k in ('closed', 'open') and number(v, 0, 5) for k, v in cfg.items()):
                    face.calibration[p] = cfg
        except (OSError, ValueError, AttributeError):
            print('Ignoring invalid camera calibration; capture again.', flush=True)

    def save_face():
        temp = face_path.with_suffix('.tmp')
        temp.write_text(json.dumps(face.calibration, indent=2))
        temp.replace(face_path)

    if calibration_path.exists():
        try:
            saved = json.loads(calibration_path.read_text())
            if not isinstance(saved, dict) or any(not isinstance(saved.get(p), dict) for p in "AB"):
                raise ValueError("Invalid calibration file")
            # Replay only validated finite calibration shapes from this server's own file.
            for p in "AB":
                for kind, value in saved[p].items():
                    if kind in COLORS and isinstance(value, list) and len(value) == 3 and all(number(v, 0, 1) for v in value):
                        game.calibration[p][kind] = value
                    elif p == "B" and kind in ("bright", "dark") and number(value, 0, 65499):
                        game.calibration[p][kind] = value
                    elif kind in ("neutral", "right", "down") and isinstance(value, dict) and all(number(value.get(k), 0, 1023) for k in ("x", "y")):
                        game.calibration[p][kind] = value
                cfg = game.calibration[p]
                for kind in ("right", "down"):
                    if kind in cfg:
                        if "neutral" not in cfg:
                            del cfg[kind]
                            continue
                        axis = direction_axis(cfg, kind)
                        if abs(cfg[kind][axis]-cfg["neutral"][axis]) < 150:
                            del cfg[kind]
                if all(k in cfg for k in ("neutral", "right", "down")) and direction_axis(cfg, "right") == direction_axis(cfg, "down"):
                    del cfg["down"]
        except (OSError, ValueError, TypeError) as exc:
            raise SystemExit(f"Cannot load calibration.json: {exc}. Rename that file and retry.")
    controller_settings_path = state_dir / 'controller-settings.json'
    if controller_settings_path.exists():
        try:
            settings = json.loads(controller_settings_path.read_text())
            if type(settings.get('invertHorizontalA')) is bool:
                game.invert_horizontal = settings['invertHorizontalA']
            if type(settings.get('invertHorizontalB')) is bool:
                game.invert_horizontal_b = settings['invertHorizontalB']
        except (OSError, ValueError, AttributeError):
            print('Invalid controller direction settings; using the calibrated direction.', flush=True)

    def save_controller_settings():
        temp = controller_settings_path.with_suffix('.tmp')
        temp.write_text(json.dumps({'invertHorizontalA': game.invert_horizontal, 'invertHorizontalB': game.invert_horizontal_b}))
        temp.replace(controller_settings_path)

    token_path = state_dir / "player-links.json"
    if token_path.exists():
        tokens = json.loads(token_path.read_text())
        if not isinstance(tokens, dict) or any(not isinstance(tokens.get(p), str) or len(tokens[p]) < 24 for p in "AB"):
            raise SystemExit("Invalid player-links.json. Restore the file or remove it to generate new player links.")
    else:
        tokens = {p: secrets.token_urlsafe(24) for p in "AB"}
        with open(token_path, "x", opener=lambda path, flags: os.open(path, flags, 0o600)) as stream:
            json.dump(tokens, stream)
    try:
        revision = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        revision = "local-copy"
    version = int(time.time() * 1_000_000)

    def save_calibration():
        temp = calibration_path.with_suffix(".tmp")
        temp.write_text(json.dumps(game.calibration, indent=2))
        temp.replace(calibration_path)

    # Valid saved references are reused; players can recalibrate explicitly.
    game.prepare_navigation()

    async def sensor(player, url):
        while True:
            try:
                async with connect(url, open_timeout=5, max_size=1500000) as ws:
                    sensor_channels[player] = ws
                    light_modes[player] = None
                    light_sent[player] = float('-inf')
                    await ws.send(json.dumps({"type": "camera_role", "role": player}))
                    game.inputs[player] = None
                    game.history[player].clear()
                    print(f"Sensor {player} connected", flush=True)
                    async for message in ws:
                        packet = json.loads(message)
                        now = time.monotonic()
                        if packet.get('type')=='audio_play_status':
                            puzzle.accept_playback(player,packet)
                            continue
                        if packet.get('type') in ('audio_clip','audio_error','audio_status'):
                            puzzle.accept_audio(player, packet)
                            continue
                        game.ingest(player, packet, now)
                        face.ingest(player, packet.get('camera'), now)
            except (OSError, ValueError, WebSocketException, TimeoutError) as exc:
                print(f"Sensor {player}: {exc}; retrying in 2 seconds", flush=True)
            finally:
                sensor_channels.pop(player, None)
                game.inputs[player] = None
                game.history[player].clear()
            await asyncio.sleep(2)

    async def puzzle_action(player, action, round_id):
        if game.updating(time.monotonic()):
            raise ValueError('Installing an update. Please wait.')
        if puzzle.paused(game, time.monotonic()) and not (isinstance(action,dict) and action.get('type') in ('stop','play','preview')):
            raise ValueError('Open both Challenge 3 pages and connect both calibrated joysticks.')
        if isinstance(action, dict) and action.get('type') == 'next_round':
            return await ready_action(player, 'next_round', 3)
        if session['proposal'] and isinstance(action, dict) and action.get('type') not in ('stop','play','preview'):
            raise ValueError('Waiting for both players to be ready.')
        old_capture,old_round,old_speaker=puzzle.capture_id,puzzle.round,('A' if puzzle.role('A')=='speaker' else 'B')
        intent=puzzle.perform(player,action,round_id)
        if (action.get('type')=='next_round' or (action.get('type')=='lock_submit' and puzzle.round in puzzle.opened and puzzle.recording in ('STARTING','RECORDING'))) and old_capture and old_speaker in sensor_channels:
            if action.get('type')=='lock_submit':
                puzzle.recording='UPLOADING'
            try:
                await sensor_channels[old_speaker].send(json.dumps({'type':'audio_stop','captureId':old_capture,'roundId':old_round}))
            except (OSError,WebSocketException):
                pass
        if action.get('type')=='next_round':
            for output in list(sensor_channels.values()):
                try:await output.send(json.dumps({'type':'audio_stop_playback'}))
                except (OSError,WebSocketException):pass
        if intent:
            channel=sensor_channels.get(player)
            if channel is None:
                puzzle.accept_playback(player,{'type':'audio_play_status','playId':intent.get('playId'),'clipId':intent.get('clipId'),'roundId':puzzle.round,'status':'ERROR','error':'Pi speaker controller disconnected.'}) if intent['type'] in ('audio_play','audio_stop_playback') else puzzle.accept_audio(player,{'type':'audio_error','captureId':puzzle.capture_id,'roundId':puzzle.round,'error':'Controller disconnected.'})
            else:
                try:
                    if player == 'B' and intent['type'] == 'audio_play':
                        intent = {**intent, 'volume':100}
                    await channel.send(json.dumps(intent))
                except (OSError, WebSocketException):
                    puzzle.accept_playback(player,{'type':'audio_play_status','playId':intent.get('playId'),'clipId':intent.get('clipId'),'roundId':puzzle.round,'status':'ERROR','error':'Pi speaker controller disconnected.'}) if intent['type'] in ('audio_play','audio_stop_playback') else puzzle.accept_audio(player,{'type':'audio_error','captureId':puzzle.capture_id,'roundId':puzzle.round,'error':'Controller disconnected.'})

    async def apply_challenge(target, expected_version, restart=False):
        if game.updating(time.monotonic()):
            raise ValueError('Installing an update. Please wait.')
        if type(target) is not int or target not in (1, 2, 3):
            raise ValueError('Choose Challenge 1, 2 or 3.')
        if type(expected_version) is not int or expected_version != session['version']:
            raise ValueError('Your partner changed the game. Wait for the updated screen and try again.')
        if not restart and target == session['challenge']:
            return 'This challenge is already selected.'
        old_capture, old_round = puzzle.capture_id, puzzle.round
        old_speaker = 'A' if puzzle.role('A') == 'speaker' else 'B'
        # Invalidate in-flight captures and puzzle messages before awaiting I/O.
        if target == 2:
            game.prepare_navigation()
        else:
            game.reset()
        save_calibration()
        face.active = False
        puzzle.active = False
        puzzle.round = 0
        puzzle.opened.clear()
        puzzle.reset_round()
        if target == 1:
            face.reset()
        elif target == 3:
            puzzle.active = True
        session.update(challenge=target, version=session['version'] + 1)
        for owner, output in list(sensor_channels.items()):
            try:
                if old_capture and owner == old_speaker:
                    await output.send(json.dumps({'type':'audio_stop', 'captureId':old_capture, 'roundId':old_round}))
                await output.send(json.dumps({'type':'audio_stop_playback'}))
            except (OSError, WebSocketException):
                pass
        return ('Restarted' if restart else 'Selected') + f' Challenge {target} for both players. ' + ('Calibrate colors and brightness for this game.' if target == 2 else 'Calibration kept.')

    async def ready_action(player, action, target, expected_version=None, proposal_id=None):
        nonlocal proposal_serial
        async with session_lock:
            if game.updating(time.monotonic()):
                raise ValueError('Installing an update. Please wait.')
            if expected_version is not None and (type(expected_version) is not int or expected_version != session['version']):
                raise ValueError('The game changed. Wait for the updated screen and try again.')
            if action not in ('select', 'restart', 'new_game', 'start', 'next_round', 'face_next') or type(target) is not int or target not in (1, 2, 3):
                raise ValueError('Choose a valid challenge action.')
            proposal = session['proposal']
            if proposal_id is not None and (type(proposal_id) is not int or not proposal or proposal['id'] != proposal_id):
                raise ValueError('That ready check ended. Wait for the updated screen.')
            if action == 'select' and target == session['challenge'] and not proposal:
                return 'This challenge is already selected.'
            if action == 'start':
                game.check_start(time.monotonic())
            if action == 'face_next' and (not face.round_done or face.done):
                raise ValueError('Match the current face before preparing for the next face.')
            if action == 'next_round' and (not puzzle.active or puzzle.round != 0 or 0 not in puzzle.opened):
                raise ValueError('Open the current lock before preparing for the next round.')
            if proposal and (proposal['action'], proposal['challenge']) != (action, target):
                if action=='new_game':
                    # A new run supersedes an unfinished request from the old run.
                    # Old readiness votes/IDs must never authorize the new run.
                    session['proposal']=proposal=None
                else:
                    raise ValueError('A ready check is already open. Join it or cancel it before choosing another action.')
            if not proposal:
                proposal_serial += 1
                proposal = {'id':proposal_serial, 'action':action, 'challenge':target, 'ready':{'A':False, 'B':False}}
                if action == 'face_next':
                    proposal['roundIndex'] = face.round_index
                session['proposal'] = proposal
                game.wait_neutral = True
                for menu in puzzle.menus.values():
                    menu.update(armed=False, held=None, progress=0, fired=False)
            proposal['ready'][player] = True
            if not all(proposal['ready'][p] and game.views[p] for p in 'AB'):
                return 'You are ready. Waiting for the other player.'
            # Only two distinct connected player roles can complete a ready check.
            try:
                if action in ('select', 'restart', 'new_game'):
                    text = await apply_challenge(target, session['version'], action in ('restart','new_game'))
                elif action == 'face_next':
                    face.next_round(proposal['roundIndex'])
                    session['version'] += 1
                    text = 'Both players are ready. Match the next face together.'
                elif action == 'start':
                    game.start(time.monotonic())
                    session['version'] += 1
                    text = 'Both players are ready. Challenge started.'
                else:
                    old_capture, old_round = puzzle.capture_id, puzzle.round
                    old_speaker = 'A' if puzzle.role('A') == 'speaker' else 'B'
                    puzzle.perform(player, {'type':'next_round'}, old_round)
                    session['version'] += 1
                    for owner, output in list(sensor_channels.items()):
                        try:
                            if old_capture and owner == old_speaker:
                                await output.send(json.dumps({'type':'audio_stop','captureId':old_capture,'roundId':old_round}))
                            await output.send(json.dumps({'type':'audio_stop_playback'}))
                        except (OSError, WebSocketException):
                            pass
                    text = 'Both players are ready. Roles swapped for round two.'
            finally:
                session['proposal'] = None
            return text

    async def browser(ws):
        nonlocal version
        query = parse_qs(urlsplit(ws.request.path).query)
        token = query.get("token", [""])[0]
        player = next((p for p in "AB" if token.isascii() and secrets.compare_digest(token, tokens[p])), None)
        if player is None:
            await ws.close(1008, "Use a player link printed by game_server.py")
            return
        game.views[player] += 1
        is_camera=query.get("camera")==["1"]
        if is_camera:
            camera_views[player] += 1
        is_puzzle=query.get("chapter")==["3"]
        if is_puzzle:
            puzzle.viewers[player] += 1

        async def snapshots():
            nonlocal version
            while True:
                version += 1
                now = time.monotonic()
                snapshot = puzzle.snapshot(player,version,game,now) if is_puzzle else game.snapshot(player, version, now)
                if query.get('camera') == ['1']:
                    snapshot['cameraState'] = face.snapshot(player, now, game.views)
                if is_puzzle and session['proposal']:
                    waiting=session['proposal']
                    can_confirm=waiting['action']=='next_round' and not waiting['ready'][player]
                    snapshot['privateState']['buttonCue']='pulse' if can_confirm else 'off'
                    snapshot['privateState']['buttonHint']='Press the blue button when you are ready.' if can_confirm else 'Waiting for your partner to be ready.'
                snapshot['session'] = dict(session)
                if session['proposal']:
                    snapshot['paused'] = True
                    snapshot['pauseReason'] = 'Waiting for both players to be ready.'
                await ws.send(json.dumps(snapshot, allow_nan=False))
                await asyncio.sleep(0.05)

        sender = asyncio.create_task(snapshots())
        try:
            async for raw in ws:
                try:
                    msg = json.loads(raw)
                    if not isinstance(msg, dict):
                        raise ValueError("Invalid command")
                    requested_challenge = 1 if is_camera else 3 if is_puzzle else 2
                    if msg.get('type') in ('session_ready', 'session_cancel'):
                        proposal = session['proposal']
                        if type(msg.get('proposalId')) is not int or not proposal or msg['proposalId'] != proposal['id']:
                            raise ValueError('That ready check ended. Wait for the updated screen.')
                        if msg['type'] == 'session_cancel':
                            async with session_lock:
                                if not session['proposal'] or session['proposal']['id'] != msg['proposalId']:
                                    raise ValueError('That ready check ended. Wait for the updated screen.')
                                session['proposal'] = None
                            text = 'Ready check cancelled. Continue the current game.'
                        else:
                            text = await ready_action(player, proposal['action'], proposal['challenge'], msg.get('sessionVersion'), msg['proposalId'])
                        await ws.send(json.dumps({'type':'notice', 'message':text, 'ok':True, 'busy':False}))
                        continue
                    if msg.get('type') == 'face_next':
                        if not is_camera or type(msg.get('roundIndex')) is not int or msg['roundIndex'] != face.round_index:
                            raise ValueError('That face round changed. Wait for the updated screen.')
                        text = await ready_action(player, 'face_next', 1, msg.get('sessionVersion'))
                        await ws.send(json.dumps({'type':'notice', 'message':text, 'ok':True, 'busy':False}))
                        continue
                    if msg.get('type') == 'new_game':
                        text = await ready_action(player,'new_game',1,msg.get('sessionVersion'))
                        await ws.send(json.dumps({'type':'notice','message':text,'ok':True,'busy':False}))
                        continue
                    if msg.get('type') in ('select_challenge', 'restart_challenge', 'face_restart', 'puzzle_restart', 'restart'):

                        restart = msg['type'] != 'select_challenge'
                        target = requested_challenge if restart else msg.get('challenge')
                        if restart and session['challenge'] not in (None, requested_challenge):
                            raise ValueError('Your partner changed the challenge. Wait for the new screen.')
                        text = await ready_action(player, 'restart' if restart else 'select', target, msg.get('sessionVersion'))
                        await ws.send(json.dumps({'type':'notice', 'message':text, 'ok':True, 'busy':False}))
                        continue
                    if session['challenge'] not in (None, requested_challenge):
                        raise ValueError('Challenge changed. Joining your partner’s selected challenge…')
                    if msg.get('sessionVersion') is not None and msg['sessionVersion'] != session['version']:
                        raise ValueError('Game restarted. Wait for the updated screen.')
                    if session['proposal'] and msg.get('type') == 'manual_confirm_color':
                        raise ValueError('Waiting for both players to be ready.')
                    if msg.get('type') == 'puzzle_enter':
                        if not is_puzzle:
                            raise ValueError('Use a Challenge 3 player link.')
                        if game.updating(time.monotonic()):
                            raise ValueError('Installing an update. Please wait.')
                        if game.started and game.phase!='COMPLETE':
                            raise ValueError('Finish or restart Challenge 2 before opening Challenge 3.')
                        if face.active and not face.done and any(camera_views.values()):
                            raise ValueError('Finish the camera challenge or close its pages before testing Challenge 3.')
                        if not any(camera_views.values()):
                            face.active=False
                        if session['challenge'] is None:
                            text = await ready_action(player, 'select', 3, msg.get('sessionVersion'))
                        else:
                            puzzle.active=True
                            text='Challenge 3 connected. Release both joysticks to begin.'
                    elif msg.get('type') == 'puzzle_action':
                        if not is_puzzle:
                            raise ValueError('Use the Challenge 3 page.')
                        if msg.get('roundToken')!=puzzle.round_token:
                            raise ValueError('Puzzle round changed. Wait for the new screen.')
                        text = await puzzle_action(player,msg.get('action'),msg.get('roundId')) or 'Action accepted.'
                    elif msg.get('type') in ('face_enter', 'face_capture', 'face_restart'):
                        if game.updating(time.monotonic()):
                            raise ValueError('Installing an update. Please wait.')
                        if game.started and game.phase != 'COMPLETE':
                            raise ValueError('Challenge 2 is active. Finish it before restarting Challenge 1.')
                        if msg['type'] == 'face_enter':
                            if session['challenge'] is None:
                                text = await ready_action(player, 'select', 1, msg.get('sessionVersion'))
                            else:
                                face.active = not face.done and not face.round_done
                                text = 'Camera challenge connected.'
                        else:
                            face.capture(player, msg.get('step'), time.monotonic())
                            save_face()
                            text = 'Camera pose saved.'
                    elif msg.get("type") == "calibrate":
                        if game.updating(time.monotonic()):
                            raise ValueError("Installing an update. Retry calibration in a moment.")
                        step = msg.get("step")
                        if step not in (*COLORS, "bright", "dark", "neutral", "right", "down"):
                            raise ValueError("Unknown calibration step")
                        if (game.started and not game.recalibrating[player]) or game.capturing[player]:
                            raise ValueError("Choose Recalibrate first, or finish your current capture.")
                        epoch = game.calibration_epoch[player]
                        game.capturing[player] = step
                        try:
                            await ws.send(json.dumps({"type": "notice", "message": f"Capturing {step}: hold still…", "busy": True}))
                            await asyncio.sleep(0.5)
                            if epoch != game.calibration_epoch[player]:
                                raise ValueError("Capture cancelled because setup was reset.")
                            if ws.state.name != "OPEN":
                                raise ValueError("Capture cancelled: player disconnected.")
                            game.capture(player, step, time.monotonic())
                            save_calibration()
                            text = f"Saved {step} for player {player}."
                            if step == "neutral":
                                text += " Now capture RIGHT and DOWN."
                        finally:
                            if epoch == game.calibration_epoch[player]:
                                game.capturing[player] = None
                    elif msg.get("type") == "reset_calibration":
                        game.reset_calibration(player, msg.get("scope"))
                        save_calibration()
                        text = f"Recalibrating {msg['scope']} for player {player}. Game progress is preserved."
                    elif msg.get("type") == "resume_calibration":
                        game.resume_calibration(player, time.monotonic())
                        save_calibration()
                        text = "Calibration saved. Your game continues from the same position and checkpoint."
                    elif msg.get("type") == "cancel_calibration":
                        game.cancel_calibration(player)
                        save_calibration()
                        text = "Previous calibration restored. Continue your saved game."
                    elif msg.get("type") == "manual_confirm_color":
                        game.manual_confirm(player, msg.get("gateIndex"), time.monotonic())
                        text = "Your color was manually confirmed. Both players must finish their own task."
                    elif msg.get('type') == 'set_horizontal_inverted':
                        if game.updating(time.monotonic()):
                            raise ValueError('Installing an update. Please wait.')
                        game.set_horizontal_inverted(player, msg.get('enabled'))
                        save_controller_settings()
                        text = 'Left/right setting saved. Release both joysticks to continue.'
                    elif msg.get("type") == "start":
                        if puzzle.active and not puzzle.done and any(puzzle.viewers.values()):
                            raise ValueError('Finish or close Challenge 3 before starting Challenge 2.')
                        if face.active and not face.done:
                            raise ValueError('Finish the shared camera challenge first.')
                        text = await ready_action(player, 'start', 2, msg.get('sessionVersion'))
                    else:
                        raise ValueError("Unknown command")
                    await ws.send(json.dumps({"type": "notice", "message": text, "ok": True, "busy": False}))
                except (ValueError, TypeError, OSError) as exc:
                    await ws.send(json.dumps({"type": "notice", "message": str(exc), "ok": False, "busy": False}))
        except ConnectionClosed:
            pass
        finally:
            game.views[player] -= 1
            if not game.views[player] and session['proposal']:
                session['proposal']['ready'][player] = False
            if is_camera:
                camera_views[player] -= 1
            if is_puzzle:
                puzzle.viewers[player] -= 1
                if not puzzle.viewers[player] and puzzle.role(player)=='speaker' and puzzle.recording in ('STARTING','RECORDING'):
                    try:
                        await puzzle_action(player,{'type':'stop'},puzzle.round)
                    except ValueError:
                        pass
            sender.cancel()
            await asyncio.gather(sender, return_exceptions=True)

    loop = asyncio.get_running_loop()

    async def update_lock(begin):
        if begin:
            if not game.safe_to_update() or (face.active and any(game.views.values())) or (puzzle.active and not puzzle.done and any(puzzle.viewers.values())):
                return False
            game.maintenance_until = time.monotonic() + 120
        else:
            game.maintenance_until = 0.0
        return True

    class FrontendHandler(SimpleHTTPRequestHandler):
        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def json_response(self, data, status=200):
            payload = json.dumps(data).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            request = urlsplit(self.path)
            if request.path == '/audio.wav':
                query=parse_qs(request.query)
                token=query.get('token',[''])[0]
                player=next((p for p in 'AB' if token.isascii() and secrets.compare_digest(token,tokens[p])),None)
                clip_id=query.get('id',[''])[0]
                data=puzzle.audio_for(player,clip_id) if player else None
                if data is None:
                    self.json_response({'ok':False},404)
                else:
                    self.send_response(200)
                    self.send_header('Content-Type','audio/wav')
                    self.send_header('Content-Length',str(len(data)))
                    self.end_headers();self.wfile.write(data)
                return
            if request.path == "/healthz":
                self.json_response({"ok": True, "revision": revision, "started": game.started,
                                    "phase": game.phase, "safeToUpdate": game.safe_to_update() and not (face.active and any(game.views.values())) and not (puzzle.active and not puzzle.done and any(puzzle.viewers.values())),
                                    "updating": game.updating(time.monotonic())})
                return
            if request.path in ('/lobby/A','/lobby/B'):
                player=request.path[-1]
                self.send_response(303)
                self.send_header('Location','/lobby.html?'+urlencode({'player':player,'token':tokens[player],'port':args.ws_port}))
                self.send_header('Content-Length','0')
                self.end_headers()
                return
            if request.path in ("/join/A", "/join/B", "/camera/A", "/camera/B", "/puzzle/A", "/puzzle/B"):
                player = request.path[-1]
                self.send_response(303)
                self.send_header("Location", "/?" + urlencode({"token": tokens[player], "port": args.ws_port, **({"camera": "1"} if request.path.startswith("/camera/") else {"chapter": "3"} if request.path.startswith("/puzzle/") else {}), **({"choose":"1"} if parse_qs(request.query).get("choose")==["1"] else {})}))
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            query = parse_qs(request.query)
            if request.path == "/" and "token" not in query and query.get("mock") != ["1"]:
                self.path = "/welcome.html"
            super().do_GET()

        def do_POST(self):
            if self.client_address[0] not in ("127.0.0.1", "::1"):
                self.json_response({"ok": False}, 403)
                return
            if self.path not in ("/api/maintenance/begin", "/api/maintenance/end"):
                self.json_response({"ok": False}, 404)
                return
            future = asyncio.run_coroutine_threadsafe(update_lock(self.path.endswith("/begin")), loop)
            try:
                accepted = future.result(timeout=3)
                self.json_response({"ok": accepted}, 200 if accepted else 409)
            except TimeoutError:
                future.cancel()
                self.json_response({"ok": False}, 503)

    handler = partial(FrontendHandler, directory=str(ROOT / "frontend"))
    http = ThreadingHTTPServer(("0.0.0.0", args.http_port), handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    print("\nOpen these two PRIVATE player links (keep both browser windows open):", flush=True)
    for p in "AB":
        print(f"Player {p}: http://{args.host}:{args.http_port}/?token={tokens[p]}&port={args.ws_port}", flush=True)
    print("Camera Challenge 1 and color/joystick Challenge 2 are connected. Challenge 3 has live roles, joysticks and Pi microphone recording. Ctrl+C to stop.\n", flush=True)
    try:
        async with serve(browser, "0.0.0.0", args.ws_port, max_size=2048):
            tasks = [asyncio.create_task(sensor(p, getattr(args, f"pi_{p.lower()}"))) for p in "AB"]
            try:
                last = time.monotonic()
                while True:
                    now = time.monotonic()
                    if session['challenge']==2 and not session['proposal'] and not game.started and not any(game.recalibrating.values()):
                        # Selecting/restarting already required both players' consent.
                        # Once saved setup and live inputs are ready, no extra setup/start screen.
                        if game.automatic_setup(now):
                            save_calibration()
                        try:
                            game.start(now)
                        except ValueError:
                            pass
                    if not session['proposal']:
                        face.tick(now - last, now, camera_views)
                        game.tick(now - last, now)
                    else:
                        face.hold = 0
                        game.holds = {'A':0.0, 'B':0.0}
                        game.exit_hold = 0
                        puzzle.auto_match_since = None
                        puzzle.auto_match_progress = 0
                    if session['proposal']:
                        # A held microphone button must still stop on release while waiting.
                        actions = [entry for entry in puzzle.ptt_actions(game,now)
                                   if entry[1]['type'] == 'stop' or
                                   (entry[1]['type'] == 'next_round' and session['proposal']['action'] == 'next_round')]
                    else:
                        actions = puzzle.joystick_actions(game,now)
                    for player,action,round_id in actions:
                        try:
                            await puzzle_action(player,action,round_id)
                        except ValueError as exc:
                            puzzle.feedback=str(exc)
                    for owner,output in list(sensor_channels.items()):
                        mode,_=puzzle.button_cue(owner,game,now)
                        if session['proposal']:
                            waiting=session['proposal']
                            mode='pulse' if waiting['action']=='next_round' and not waiting['ready'][owner] else 'off'
                        # Reassert periodically: transport success does not prove the LED stayed on.
                        if mode!=light_modes[owner] or now-light_sent[owner]>=3:
                            try:
                                await output.send(json.dumps({'type':'button_light','mode':mode,'refresh':True}))
                                light_modes[owner]=mode
                                light_sent[owner]=now
                            except (OSError,WebSocketException):
                                pass
                    last = now
                    await asyncio.sleep(0.02)
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
    finally:
        http.shutdown()
        http.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="10.56.129.216")
    parser.add_argument("--pi-a", default="ws://127.0.0.1:8765")
    parser.add_argument("--pi-b", default="ws://10.56.130.50:8765")
    parser.add_argument("--http-port", type=int, default=8080)
    parser.add_argument("--ws-port", type=int, default=8766)
    try:
        asyncio.run(run(parser.parse_args()))
    except KeyboardInterrupt:
        print("Game server stopped.")
