#!/bin/bash
# Settings thumbnails (data/thumbs/<id>.jpg and <id>_bg.jpg without
# characters), rendered offscreen by the app's own Metal renderer.
# Usage: tools/spots/thumbs.sh [binary [id...]]
#   (default .build/release/BDONImmersiveHome, every Spot of data/spots/index.json)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
BIN="${1:-$ROOT/.build/release/BDONImmersiveHome}"
[ $# -eq 0 ] || shift
OUT="$ROOT/data/thumbs"
TMP="${TMPDIR:-/tmp}/bdon-thumbs.$$"
mkdir -p "$OUT" "$TMP"
trap 'rm -rf "$TMP"' EXIT

cd "$ROOT"
ids="${*:-$(python3 -c "import json; print(' '.join(s['id'] for s in json.load(open('data/spots/index.json'))))")}"
for id in $ids; do
    "$BIN" --snapshot "$TMP/$id.png" 1280 720 "$id" 1 >/dev/null
    "$BIN" --snapshot "$TMP/${id}_bg.png" 1280 720 "$id" 0 >/dev/null
    for name in "$id" "${id}_bg"; do
        sips -s format jpeg -s formatOptions 82 "$TMP/$name.png" --out "$OUT/$name.jpg" >/dev/null
    done
    case "$id" in
        30010|40009)
            BDON_REMOVE_MOBS=1 "$BIN" --snapshot "$TMP/${id}_nomob.png" 1280 720 "$id" 1 >/dev/null
            sips -s format jpeg -s formatOptions 82 "$TMP/${id}_nomob.png" --out "$OUT/${id}_nomob.jpg" >/dev/null
            ;;
    esac
done
echo "thumbnails: $(ls "$OUT" | wc -l | tr -d ' ') files in $OUT"
