"""Fast-forward the managed Git checkout and restart services only between games."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

SUBDIR = "final-project/escape-together"


def command(*args, **kwargs):
    return subprocess.check_output(args, text=True, **kwargs).strip()


def request(url, method="GET"):
    with urlopen(Request(url, method=method), timeout=4) as response:
        return json.load(response)


def main(args):
    repo = Path(args.base) / "repository"
    if command("git", "-C", str(repo), "status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("Local source edits detected. Automatic update left them unchanged.")
    command("git", "-C", str(repo), "fetch", "origin", "Fall2026")
    head = command("git", "-C", str(repo), "rev-parse", "HEAD")
    incoming = command("git", "-C", str(repo), "rev-parse", "FETCH_HEAD")
    if head == incoming:
        return
    changed = command("git", "-C", str(repo), "diff", "--name-only", head, incoming, "--", SUBDIR).splitlines()
    if not changed:
        command("git", "-C", str(repo), "merge", "--ff-only", incoming)
        return
    import ast
    for filename in ("game_server.py", "sensor_server.py"):
        ast.parse(command("git", "-C", str(repo), "show", f"{incoming}:{SUBDIR}/{filename}"))
    origin = "http://127.0.0.1:8080" if args.role == "A" else f"http://{args.host_a}:8080"
    try:
        health = request(origin + "/healthz")
    except (OSError, URLError, ValueError):
        print("Game health is unavailable; leaving the running code unchanged.")
        return
    if not health.get("safeToUpdate"):
        print("A game or calibration is active. Update deferred.")
        return
    locked = False
    if args.role == "A":
        try:
            locked = request(origin + "/api/maintenance/begin", "POST").get("ok") is True
        except (OSError, HTTPError, ValueError):
            return
        if not locked:
            return
    try:
        if f"{SUBDIR}/requirements-sensors.txt" in changed:
            requirements = command("git", "-C", str(repo), "show", f"{incoming}:{SUBDIR}/requirements-sensors.txt")
            with tempfile.TemporaryDirectory(dir=args.base) as directory:
                path = Path(directory) / "requirements.txt"
                path.write_text(requirements)
                command(sys.executable, "-m", "pip", "install", "-r", str(path))
        if args.role == "B" and not request(origin + "/healthz").get("safeToUpdate"):
            print("A player opened the game. Update deferred.")
            return
        command("git", "-C", str(repo), "merge", "--ff-only", incoming)
        code = repo / SUBDIR
        if any(name.endswith(("/sensor_server.py", "/camera_worker.py", "/camera_feed.py", "/pi_audio.py", "/audio_wav.py")) for name in changed):
            command("systemctl", "--user", "restart", "escape-sensor.service")
        if args.role == "A":
            command("systemctl", "--user", "restart", "escape-game.service")
        print(f"Updated to {incoming[:12]}.")
    finally:
        if locked:
            try:
                request(origin + "/api/maintenance/end", "POST")
            except (OSError, URLError, ValueError):
                pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", choices=("A", "B"), required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--host-a", required=True)
    main(parser.parse_args())
