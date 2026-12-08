#!/usr/bin/env bash
# One-time per-Pi installation. Players subsequently use the browser only.
set -euo pipefail
role="${1:?Expected player role A or B}"
host_a="${2:-10.56.129.216}"
host_b="${3:-10.56.130.50}"
case "$role" in A|B) ;; *) echo 'Role must be A or B'; exit 1;; esac
command -v git >/dev/null || { echo 'Install git on this Pi first.'; exit 1; }
base="$HOME/.local/share/escape-together"
repo="$base/repository"
state="$base/state"
venv="$HOME/idd-hardware/.venv"
remote='https://github.com/JindiChai/Interactive-Lab-Hub.git'
mkdir -p "$base" "$state" "$HOME/.config/systemd/user"
if [ ! -d "$repo/.git" ]; then
  git clone --depth=1 --filter=blob:none --sparse --branch Fall2026 "$remote" "$repo"
  git -C "$repo" sparse-checkout set final-project/escape-together
else
  [ "$(git -C "$repo" remote get-url origin)" = "$remote" ] || { echo 'Unexpected repository; leaving it unchanged.'; exit 1; }
  [ -z "$(git -C "$repo" status --porcelain --untracked-files=no)" ] || { echo 'Local source edits detected; leaving them unchanged.'; exit 1; }
  git -C "$repo" fetch origin Fall2026
  git -C "$repo" merge --ff-only FETCH_HEAD
fi
code="$repo/final-project/escape-together"
[ -f "$code/game_server.py" ] || { echo 'Game source missing from the repository.'; exit 1; }
if [ ! -x "$venv/bin/python" ]; then
  python3 -m venv "$venv"
fi
"$venv/bin/python" -m pip install -r "$code/requirements-sensors.txt"
if [ ! -f "$state/calibration.json" ] && [ -f "$HOME/escape-live/calibration.json" ]; then
  cp "$HOME/escape-live/calibration.json" "$state/calibration.json"
fi
"$venv/bin/python" "$code/deploy/stop_legacy.py"
cat > "$HOME/.config/systemd/user/escape-sensor.service" <<UNIT
[Unit]
Description=Escape Together sensor controller
After=network-online.target
[Service]
WorkingDirectory=$state
Environment=PYTHONUNBUFFERED=1
ExecStart=$venv/bin/python $code/sensor_server.py
Restart=on-failure
RestartSec=2
[Install]
WantedBy=default.target
UNIT
if [ "$role" = A ]; then
  cat > "$HOME/.config/systemd/user/escape-game.service" <<UNIT
[Unit]
Description=Escape Together game website
After=network-online.target escape-sensor.service
[Service]
WorkingDirectory=$state
Environment=PYTHONUNBUFFERED=1
Environment=ESCAPE_STATE_DIR=$state
ExecStart=$venv/bin/python $code/game_server.py --host $host_a --pi-b ws://$host_b:8765
Restart=on-failure
RestartSec=2
[Install]
WantedBy=default.target
UNIT
fi
cat > "$HOME/.config/systemd/user/escape-update.service" <<UNIT
[Unit]
Description=Check Escape Together Git updates between games
[Service]
Type=oneshot
ExecStart=$venv/bin/python $code/deploy/auto_update.py --role $role --base $base --host-a $host_a
UNIT
cat > "$HOME/.config/systemd/user/escape-update.timer" <<'UNIT'
[Unit]
Description=Automatic Escape Together update check
[Timer]
OnBootSec=45
OnUnitActiveSec=60
[Install]
WantedBy=timers.target
UNIT
# Linger starts the user services at boot, without an SSH login or open terminal.
sudo loginctl enable-linger "$(id -un)"
systemctl --user daemon-reload
systemctl --user enable --now escape-sensor.service escape-update.timer
systemctl --user restart escape-sensor.service
if [ "$role" = A ]; then
  systemctl --user enable --now escape-game.service
  systemctl --user restart escape-game.service
fi
"$venv/bin/python" - "$role" <<'PY'
import json, socket, sys, time
from urllib.request import urlopen
for attempt in range(20):
    try:
        if sys.argv[1] == 'A':
            with urlopen('http://127.0.0.1:8080/healthz', timeout=2) as response:
                assert json.load(response)['ok']
        else:
            with socket.create_connection(('127.0.0.1', 8765), timeout=2):
                pass
        print('Background services are ready.')
        break
    except (OSError, ValueError, AssertionError):
        time.sleep(.5)
else:
    raise SystemExit('A service did not start. Run: journalctl --user -u escape-sensor -u escape-game -n 30 --no-pager')
PY
echo "Player $role installed. Terminal windows may now be closed."
echo "Open http://$host_a:8080 on either player's browser."
