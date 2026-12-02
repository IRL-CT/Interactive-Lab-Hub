#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
exec "$HOME/idd-hardware/.venv/bin/python" game_server.py "$@"
