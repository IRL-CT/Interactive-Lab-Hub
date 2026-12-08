"""Escape Together: read a Qwiic joystick and APDS-9960; stream on port 8765."""
import asyncio
import json
import time
from camera_feed import CameraFeed
from pi_audio import PiRecorder, PiPlayback


class ButtonLight:
    """The device generates pulses; explicit refresh repairs an interrupted light."""
    def __init__(self,button):
        self.button,self.mode=button,None
    def set(self,mode,force=False):
        if mode not in ('off','pulse','solid'):
            raise ValueError('Unknown button light mode')
        if self.button is None or (mode==self.mode and not force):
            return False
        try:
            if mode=='pulse':self.button.LED_config(180,1200,300,5)
            elif mode=='solid':self.button.LED_on(220)
            else:self.button.LED_off()
            self.mode=mode
            return True
        except (AttributeError,OSError,RuntimeError,ValueError):
            return False


class Reader:
    def __init__(self, joystick, color, clock=time.monotonic, button=None):
        self.joystick, self.color, self.clock = joystick, color, clock
        self.button=button
        self.seq, self.rgba, self.color_time = 0, None, None

    def read(self):
        self.seq += 1
        errors, joystick = {}, None
        try:
            x = self.joystick.get_horizontal()
            y = self.joystick.get_vertical()
            pressed = self.joystick.get_button() == 0
            if not (0 <= x <= 1023 and 0 <= y <= 1023):
                raise ValueError("Joystick reading outside 0..1023")
            joystick = {"x": x, "y": y, "pressed": pressed}
        except (OSError, RuntimeError, ValueError) as exc:
            errors["joystick"] = str(exc)
        try:
            if self.color.color_data_ready:
                values = tuple(self.color.color_data)
                if len(values) != 4 or any(not 0 <= v <= 65535 for v in values):
                    raise ValueError("Invalid RGBC sample")
                self.rgba, self.color_time = values, self.clock()
        except (OSError, RuntimeError, ValueError) as exc:
            self.rgba, self.color_time = None, None
            errors["color"] = str(exc)
        ptt=None
        if self.button is not None:
            try:
                ptt=bool(self.button.is_button_pressed())
            except (OSError,RuntimeError,ValueError) as exc:
                errors['button']=str(exc)
        age = None if self.color_time is None else max(0, self.clock() - self.color_time)
        return {
            "type": "hardware_input", "seq": self.seq,
            "joystick": joystick, "joystickValid": joystick is not None,
            "pttButton": ptt,
            "colorRaw": dict(zip(("r", "g", "b", "clear"), self.rgba)) if self.rgba else None,
            "sensorValid": age is not None and age < 0.5,
            "colorAgeMs": round(age * 1000) if age is not None else None,
            "errors": errors,
        }


async def main():
    import board
    import qwiic_joystick
    from adafruit_apds9960.apds9960 import APDS9960
    from websockets.asyncio.server import serve
    from websockets.exceptions import ConnectionClosed

    joystick = qwiic_joystick.QwiicJoystick(address=0x20)
    if not joystick.is_connected():
        raise RuntimeError("Joystick not found at 0x20. Check i2cdetect -y 1.")
    joystick.begin()
    color = APDS9960(board.I2C())
    color.color_integration_time = 10
    color.enable_color = True
    button=None
    try:
        import qwiic_button
        candidate=qwiic_button.QwiicButton(address=0x6F)
        if candidate.begin():
            button=candidate
    except (ImportError,OSError,RuntimeError,ValueError):
        pass
    print('Push-to-talk Qwiic button '+('ready at 0x6F' if button else 'unavailable; webpage hold button remains available.'),flush=True)
    light=ButtonLight(button)
    light.set('off')
    reader = Reader(joystick, color, button=button)
    latest = None
    camera = CameraFeed()
    import atexit
    atexit.register(camera.close)

    clients=set()

    async def stream(websocket):
        clients.add(websocket)
        async def send_audio(packet):
            await websocket.send(json.dumps(packet))
        recorder=PiRecorder(send_audio)
        playback=PiPlayback(send_audio)
        async def commands():
            async for raw in websocket:
                try:
                    msg = json.loads(raw)
                    if isinstance(msg, dict) and msg.get('type') == 'camera_role' and msg.get('role') in ('A', 'B'):
                        camera.start(msg['role'])
                        if msg['role'] == 'B':
                            await playback.set_volume(100)
                    elif isinstance(msg, dict) and msg.get('type') == 'button_light':
                        light.set(msg.get('mode'),force=msg.get('refresh') is True)
                    elif isinstance(msg, dict) and msg.get('type') in ('audio_record', 'audio_stop'):
                        await recorder.command(msg)
                    elif isinstance(msg, dict) and msg.get('type') in ('audio_play','audio_stop_playback'):
                        await playback.command(msg)
                except (ValueError, TypeError):
                    pass
        receiver = asyncio.create_task(commands())
        print("Client connected", flush=True)
        try:
            while True:
                if latest is not None:
                    await websocket.send(json.dumps(latest, allow_nan=False))
                await asyncio.sleep(0.05)
        except ConnectionClosed:
            print("Client disconnected", flush=True)
        finally:
            clients.discard(websocket)
            if not clients:
                light.set('off')
            await recorder.close()
            await playback.close()
            receiver.cancel()
            await asyncio.gather(receiver, return_exceptions=True)

    # A single loop reads hardware, regardless of the number of viewers.
    async with serve(stream, "0.0.0.0", 8765, max_size=1500000):
        print("Sensor server ready on port 8765. Ctrl+C to stop.", flush=True)
        last_log = 0.0
        while True:
            latest = reader.read()
            latest["camera"] = camera.snapshot()
            if time.monotonic() - last_log >= 1:
                print(json.dumps({k: v for k, v in latest.items() if k != "camera"}), flush=True)
                last_log = time.monotonic()
            await asyncio.sleep(0.05)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Sensor server stopped.")
    except (ImportError, OSError, RuntimeError) as exc:
        raise SystemExit(f"Cannot run sensor server: {exc}") from exc
