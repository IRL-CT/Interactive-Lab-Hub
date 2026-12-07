#!/usr/bin/env bash
# Raspberry Jam: start the deck with one command.
#
#   ./lets_jam.sh              # normal run (USB speaker + PiTFT)
#   ./lets_jam.sh --no-screen     # any extra options are passed on to main.py
#
# Works from any folder: it finds its own directory, turns on the Python venv,
# frees the PiTFT from the class info screen, then runs main.py.

set -e
cd "$(dirname "$(readlink -f "$0")")"

# Turn on the virtual environment (here, or in a parent folder like ~/Interactive-Lab-Hub)
if [ -z "$VIRTUAL_ENV" ]; then
    for dir in . .. ../..; do
        if [ -f "$dir/.venv/bin/activate" ]; then
            source "$dir/.venv/bin/activate"
            break
        fi
    done
fi

# The class info screen fights main.py over the PiTFT; stop it if it's running
if systemctl is-active --quiet piscreen.service 2>/dev/null; then
    echo "Stopping piscreen.service so the deck can use the PiTFT..."
    sudo systemctl stop piscreen.service
fi

echo "Let's jam!"
exec python3 main.py --device USB "$@"
