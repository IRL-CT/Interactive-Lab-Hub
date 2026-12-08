"""The mailbox's door sensor, light and servos.

Each part is simulated until mailbox.toml gives it a real driver, so the whole
box runs with nothing wired up. If a real driver fails to start, the part
falls back to simulated and reports the fault instead of stopping the box.

Real drivers:
    door      "gpio" switch | "proximity" or "light" from a VCNL4040 (I2C 0x60)
    led       "gpio" pin    | "pca9685" channel on the servo board (I2C 0x40)
    servos    "pca9685" channel | "gpio" pin | "remote" (wired to the other box)
"""
from __future__ import annotations

import threading
import time


class _I2C:
    """One device on the Pi's I2C bus 1."""

    def __init__(self, address: int):
        import lgpio
        self.io, self.lock = lgpio, threading.Lock()
        self.handle = lgpio.i2c_open(1, address)

    def read8(self, reg):
        with self.lock:
            return self.io.i2c_read_byte_data(self.handle, reg)

    def write8(self, reg, value):
        with self.lock:
            self.io.i2c_write_byte_data(self.handle, reg, value)

    def read16(self, reg):
        with self.lock:
            return self.io.i2c_read_word_data(self.handle, reg)

    def write16(self, reg, value):
        with self.lock:
            self.io.i2c_write_word_data(self.handle, reg, value)

    def write_block(self, reg, data: bytes):
        with self.lock:
            self.io.i2c_write_i2c_block_data(self.handle, reg, data)


class Pca9685:
    """16-channel PWM board (SparkFun Servo pHAT, Adafruit servo bonnet), at 50 Hz."""
    _one = None

    @classmethod
    def get(cls):
        cls._one = cls._one or cls()
        return cls._one

    def __init__(self):
        self.bus = _I2C(0x40)
        self.bus.write8(0x00, 0x30)   # sleep, so the clock can be changed; auto-increment for block writes
        # Every output fully off. Otherwise waking the board resumes whatever
        # pulse another program last left, and a servo can jump on start-up.
        self.bus.write_block(0xFA, bytes((0, 0, 0, 0x10)))
        self.bus.write8(0xFE, 121)    # 25 MHz / (4096 * 50 Hz) - 1
        self.bus.write8(0x00, 0x20)   # wake, auto-increment registers, no restart of old outputs
        time.sleep(0.005)

    def _set(self, channel, on, off):
        # all four registers in one transaction, so the output never sees a half-written pulse
        self.bus.write_block(0x06 + 4 * channel, bytes((on & 0xFF, on >> 8, off & 0xFF, off >> 8)))

    def pulse(self, channel: int, microseconds: float):
        self._set(channel, 0, round(microseconds / 20000 * 4096))

    def duty(self, channel: int, fraction: float):
        if fraction >= 1:
            self._set(channel, 0x1000, 0)       # fully on
        elif fraction <= 0:
            self._set(channel, 0, 0x1000)       # fully off
        else:
            self._set(channel, 0, round(fraction * 4095))


class Vcnl4040:
    """Proximity (to about 20 cm) and ambient light sensor."""
    _one = None

    @classmethod
    def get(cls):
        cls._one = cls._one or cls()
        return cls._one

    def __init__(self):
        self.bus = _I2C(0x60)
        if self.bus.read16(0x0C) != 0x0186:
            raise OSError("the device at I2C 0x60 is not a VCNL4040")
        self.bus.write16(0x00, 0x0000)  # ambient light on
        self.bus.write16(0x03, 0x0800)  # proximity on, 16-bit readings
        self.bus.write16(0x04, 0x0700)  # strongest IR pulse, for the longest reach

    def proximity(self) -> int:
        return self.bus.read16(0x08)    # bigger = something closer

    def light(self) -> float:
        return self.bus.read16(0x09) * 0.1  # lux


class _Part:
    """Shared by door, light and servos: start the real driver or fall back to simulated."""
    kind = "sim"
    fault = None

    def _start(self, kind: str, starters: dict):
        if kind == "sim":
            return
        try:
            if kind not in starters:
                raise ValueError(f"unknown driver {kind!r}")
            starters[kind]()
            self.kind = kind
        except Exception as e:  # missing library, nothing on the bus, bad pin...
            self.fault = f"{kind} driver failed ({e}); simulated instead"


class Door(_Part):
    def __init__(self, c: dict):
        self.threshold, self.invert = c["threshold"], c["invert"]
        self.sim_open, self.value, self.last = False, None, False

        def gpio():
            from gpiozero import Button
            self.switch = Button(c["pin"], pull_up=True)

        def sensor():
            self.sensor = Vcnl4040.get()

        self._start(c["sensor"], {"gpio": gpio, "proximity": sensor, "light": sensor})

    def is_open(self) -> bool:
        try:
            if self.kind == "sim":
                return self.sim_open
            if self.kind == "gpio":
                is_open = not self.switch.is_pressed
            elif self.kind == "proximity":   # a shut door sits close to the sensor
                self.value = self.sensor.proximity()
                is_open = self.value < self.threshold
            else:                            # an open door lets daylight in
                self.value = self.sensor.light()
                is_open = self.value > self.threshold
            self.last, self.fault = is_open != self.invert, None
        except OSError as e:
            self.fault = f"sensor read failed ({e})"
        return self.last

    def status(self) -> dict:
        return {"kind": self.kind, "value": self.value, "threshold": self.threshold, "fault": self.fault}


class Led(_Part):
    def __init__(self, c: dict):
        self.on = False

        def gpio():
            from gpiozero import LED
            self.pin = LED(c["pin"])

        def board():
            self.board, self.channel = Pca9685.get(), c["channel"]

        self._start(c["driver"], {"gpio": gpio, "pca9685": board})

    def set(self, on: bool):
        self.on = on
        try:
            if self.kind == "gpio":
                self.pin.value = on
            elif self.kind == "pca9685":
                self.board.duty(self.channel, 1 if on else 0)
        except OSError as e:
            self.fault = f"could not switch ({e})"

    def blink(self, times: int = 3):
        for _ in range(times):
            self.set(False)
            time.sleep(0.15)
            self.set(True)
            time.sleep(0.15)

    def status(self) -> dict:
        return {"kind": self.kind, "on": self.on, "fault": self.fault}


class Servo(_Part):
    """A hobby servo with named positions, e.g. {"closed": 0, "open": 40} degrees.

    Degrees are on the SparkFun servo HAT library's scale (pi_servo_hat with its
    defaults), so angles found with that library carry over unchanged: 0 deg is
    a 1.0 ms pulse and 90 deg a 2.0 ms pulse. Up to 135 deg (2.5 ms) is allowed.

    Driver "remote" means the servo is wired to the other box: each move is
    sent there, and the other box's own config decides the angles.
    """
    MAX_ANGLE = 135

    def __init__(self, c: dict, positions: dict, remote=None):
        self.positions, self.angle, self.at = positions, None, None
        self.speed = c["speed"]       # degrees a second; 0 = jump straight to the angle
        self.lock = threading.Lock()  # quick repeated nudges queue up instead of fighting

        def gpio():
            from gpiozero import AngularServo
            self.pin = AngularServo(c["pin"], initial_angle=None, min_angle=0, max_angle=self.MAX_ANGLE,
                                    min_pulse_width=0.001, max_pulse_width=0.0025)

        def board():
            self.board, self.channel = Pca9685.get(), c["channel"]

        def other_box():
            if remote is None:
                raise ValueError("there is no other box to move it; set box.peer_url")
            self.remote = remote

        self._start(c["driver"], {"gpio": gpio, "pca9685": board, "remote": other_box})

    def move(self, angle: float):
        with self.lock:
            self._move(angle)

    def _move(self, angle: float):
        angle = max(0.0, min(float(self.MAX_ANGLE), float(angle)))
        start, self.angle = self.angle, angle
        self.at = next((name for name, a in self.positions.items() if a == angle), None)
        if self.kind == "remote":
            return self._send({"angle": angle})
        try:
            # Sweep one degree at a time from the last known angle. The first
            # move after start-up has no known start, so it goes straight there.
            sweep = start is not None and self.speed > 0
            steps = max(1, round(abs(angle - start))) if sweep else 1
            for i in range(1, steps + 1):
                a = start + (angle - start) * i / steps if sweep else angle
                if self.kind == "gpio":
                    self.pin.angle = a
                elif self.kind == "pca9685":
                    self.board.pulse(self.channel, 1000 + 1000 * a / 90)
                if sweep:
                    time.sleep(1 / self.speed)
            self.fault = None
        except OSError as e:
            self.fault = f"could not move ({e})"

    def go(self, name: str):
        if self.kind == "remote":
            self.at, self.angle = name, None
            return self._send({"to": name})
        self.move(self.positions[name])

    def _send(self, request: dict):
        try:
            self.remote(request)
            self.fault = None
        except Exception as e:
            self.fault = f"the other box did not move it ({getattr(e, 'reason', e)})"

    def where(self) -> str:
        """Where the servo is, for the log."""
        if self.kind == "remote":
            return "servo on the other box"
        return "not moved yet" if self.angle is None else f"{self.angle:.0f} deg"

    def status(self) -> dict:
        return {"kind": self.kind, "angle": self.angle, "at": self.at, "positions": self.positions,
                "max_angle": self.MAX_ANGLE, "speed": self.speed, "fault": self.fault,
                "channel": getattr(self, "channel", None)}

    def use_channel(self, channel: int):
        """Drive the servo from another port of the servo board. The old port is
        switched off, and the angle is unknown until the next move."""
        with self.lock:
            self.board.duty(self.channel, 0)
            self.channel, self.angle, self.at = channel, None, None


_probe = None


def found() -> dict:
    """What is on the I2C bus, whether or not the config uses it. For the dashboard.

    Lets you watch the raw sensor readings and pick a threshold before the
    door sensor is switched on in mailbox.toml.
    """
    global _probe
    if _probe is None:  # look once; the readings below are live
        _probe = {"sensor": None, "servo_board": False}
        try:
            _probe["sensor"] = Vcnl4040.get()
        except Exception:
            pass
        try:
            _I2C(0x40).read8(0x00)
            _probe["servo_board"] = True
        except Exception:
            pass
    out = {"servo_board": _probe["servo_board"]}
    if _probe["sensor"]:
        try:
            out["proximity"] = _probe["sensor"].proximity()
            out["light"] = round(_probe["sensor"].light(), 1)
        except OSError:
            pass
    return out
