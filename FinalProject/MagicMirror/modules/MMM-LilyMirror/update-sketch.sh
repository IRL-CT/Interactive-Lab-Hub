#!/usr/bin/env bash
# Pull the latest visualizer from the p5 web editor into sketch/ (unmodified).
# Usage:  ./update-sketch.sh                       (default sketch)
#         ./update-sketch.sh <p5 editor sketch URL>
set -euo pipefail
URL="${1:-https://editor.p5js.org/pallvisrinivas/sketches/MJa5ypkMr}"
USER_ID=$(echo "$URL" | sed -E 's#.*editor.p5js.org/([^/]+)/(sketches|full)/.*#\1#')
SKETCH_ID=$(echo "$URL" | sed -E 's#.*/(sketches|full)/([^/?#]+).*#\2#')
DIR="$(cd "$(dirname "$0")" && pwd)/sketch"
TMP=$(mktemp)
curl -fsSL "https://editor.p5js.org/editor/$USER_ID/projects/$SKETCH_ID" -o "$TMP"
# keep the current copy in case it had local changes (e.g. the stretch section)
cp "$DIR/sketch.js" "$DIR/sketch.js.bak" && echo "previous sketch.js saved as sketch/sketch.js.bak"
python3 - "$TMP" "$DIR" <<'PY'
import json, sys, pathlib
p = json.load(open(sys.argv[1])); out = pathlib.Path(sys.argv[2])
print("sketch:", p.get("name"), "| updated", p.get("updatedAt"))
for f in p["files"]:
    if f["name"] in ("sketch.js", "style.css"):
        (out / f["name"]).write_text(f.get("content", ""))
        print("  wrote", f["name"], len(f.get("content", "")), "bytes")
    elif f.get("fileType") == "file" and f["name"] != "index.html":
        print("  note: extra file not copied:", f["name"])
PY
rm -f "$TMP"
echo "Done. Reload the mirror (Ctrl+R on it, or restart MagicMirror)."
