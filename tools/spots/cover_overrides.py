#!/usr/bin/env python3
"""Reviewed per-Spot coverage for ultra-wide source geometry, no asset changes."""
import json
import sys
from pathlib import Path


def apply(root: Path):
    for spot in json.loads((root / "index.json").read_text()):
        if spot["id"] != "50009":
            continue
        path = root / spot["dir"] / "cover.json"
        if not path.is_file():
            continue
        cover = json.loads(path.read_text())
        values = dict(zip(cover["aspects"], cover["zoom"]))
        # The 1.4 yard's original measured 32:9 limit was clamped at 0.7.
        # Nine pointer positions measured the largest no-sky crop at
        # 3.0: 0.7679, 3.2: 0.7195, 32:9: 0.6476. Leave normal screens
        # and all other Spots unchanged. Use a little extra lens headroom.
        if values.get(3.5556, 1) <= 0.7001:
            for aspect, zoom in [(3.0, 0.75), (3.2, 0.70), (3.5556, 0.63)]:
                values[aspect] = min(values.get(aspect, 1), zoom)
            points = sorted(values.items())
            revised = {"aspects": [a for a, _ in points], "zoom": [z for _, z in points]}
            if revised != cover:
                path.write_text(json.dumps(revised, separators=(",", ":")))


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
