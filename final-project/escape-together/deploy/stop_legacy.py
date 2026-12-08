"""Stop only this user's known manually launched Escape Together programs."""
import os
from pathlib import Path
import signal
import time


def is_legacy(arguments, cwd, home):
    allowed = {home / "idd-hardware/sensor_server.py", home / "escape-live/game_server.py"}
    return (bool(arguments) and Path(arguments[0]).name.startswith("python")
            and any((Path(arg) if Path(arg).is_absolute() else cwd / arg).resolve() in allowed
                    for arg in arguments[1:] if arg.endswith(".py")))


if __name__ == "__main__":
    for entry in Path("/proc").glob("[0-9]*"):
        try:
            if entry.stat().st_uid != os.getuid() or int(entry.name) == os.getpid():
                continue
            args = entry.joinpath("cmdline").read_bytes().decode().strip("\0").split("\0")
            if is_legacy(args, entry.joinpath("cwd").resolve(), Path.home()):
                os.kill(int(entry.name), signal.SIGTERM)
                print(f"Stopped legacy {Path(args[-1]).name}")
        except (OSError, ValueError):
            continue
    time.sleep(1)
