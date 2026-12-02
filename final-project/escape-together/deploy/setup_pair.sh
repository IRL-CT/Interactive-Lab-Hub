#!/usr/bin/env bash
# Run once on the Mac. Both Pi installations then run and update in the background.
set -euo pipefail
host_a="${1:-10.56.129.216}"
host_b="${2:-10.56.130.50}"
raw='https://raw.githubusercontent.com/SinaL0123/Interactive-Lab-Hub/Fall2026/final-project/escape-together'
echo 'One-time controller setup. Enter each Pi password when SSH asks.'
for role in B A; do
  host="$host_a"
  if [ "$role" = B ]; then host="$host_b"; fi
  echo "Installing player $role on $host"
  ssh -tt "pi@$host" "curl -fsSL '$raw/deploy/install.sh' | bash -s -- '$role' '$host_a' '$host_b'" </dev/tty
done
echo "Setup finished. Players open http://$host_a:8080 and choose A or B."
echo 'No SSH windows are needed for playing. Git updates are checked automatically.'
