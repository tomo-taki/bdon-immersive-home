"""Render Hotaru's boots under the foreground table in Spot 40006."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
SPOT = "40006"
ROOM = "home_004_millsage_02_cafe_0101"
SITUATION = ROOM + "_03"


def main():
    binary = Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        ids = root / "ids.txt"
        garage = "home_004_millsage_02_garage_0101"
        ids.write_text(f"{SPOT} {SITUATION}\n40002 {garage}_01\n")
        spots = root / "data/spots"
        subprocess.run(
            [sys.executable, ROOT / "tools/spots/build_spot.py", spots, ids, ROOT / "data/source"],
            check=True,
        )
        # The garage child has its own position and scale in the Unity prefab.
        scene = json.loads((spots / garage / "40002/spot.json").read_text())
        legs = next(c for c in scene["characters"] if c["name"] == "Hotaru_back")
        assert legs["order"] == 2
        assert round(legs["world"][5], 6) == 0.056703, "garage legs use the body scale"
        assert [round(v, 4) for v in legs["world"][12:15]] == [-1.8483, 1.6021, 5.001]

        shutil.copyfile(ROOT / f"data/spots/{ROOM}/{SPOT}/cover.json", spots / ROOM / SPOT / "cover.json")

        output = root / "scene.png"
        env = dict(os.environ, BDON_WARMUP="4.5")
        for key in ("NP_ONLY", "NP_NODEPTH", "BDON_POINTER", "BDON_NOCOVER"):
            env.pop(key, None)
        subprocess.run(
            [binary, "--snapshot", output, "3840", "2160", SPOT, "1"],
            cwd=root, env=env, check=True,
        )

        with Image.open(output) as image:
            # These pixels were bare floor below the clipped edge of the boot.
            for point in ((1626, 1725), (1640, 1750), (1660, 1755), (1690, 1770)):
                red, green, blue = image.getpixel(point)[:3]
                assert red > green > blue, f"boot is clipped at {point}: {(red, green, blue)}"
            # Both the vertical table leg and the lower crossbar still occlude.
            assert image.getpixel((1560, 1690))[:3] == (54, 61, 67)
            assert image.getpixel((1600, 1780))[:3] == (100, 105, 114)

    print("PASS: Hotaru's boot renders past the old cut; table stays in front")


if __name__ == "__main__":
    main()
