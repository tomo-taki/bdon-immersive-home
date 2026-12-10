"""Table legs cover Nyamu, while chair legs and shadows stay behind her."""
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/spots"))
from office_table import patch_chair

ROOM = "home_002_mujica_04_officelounge_0101"
BINARY = Path(sys.argv[1]).resolve()
SOURCE = ROOT / "data/source"


def glb_binary(path):
    data = path.read_bytes()
    size, = struct.unpack_from("<I", data, 12)
    return data[28 + size:]


def main():
    failures = []
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        spots = root / "data/spots"
        ids = root / "ids.txt"
        ids.write_text(f"20009 {ROOM}_01\n20010 {ROOM}_02\n")
        original = SOURCE / (ROOM + "_01") / "spot/room.glb"
        packaged = spots / ROOM / "room.glb"
        packaged.parent.mkdir(parents=True)
        # An earlier build patched the shared room and cached this scene's cover.
        packaged.write_bytes(patch_chair(original.read_bytes()))
        catalog = {entry["id"]: entry for entry in json.loads((ROOT / "data/spots/index.json").read_text())}
        cover = ROOT / "data/spots" / catalog["20009"]["dir"] / "cover.json"
        previous = spots / ROOM / "20009"
        previous.mkdir()
        shutil.copy(cover, previous / cover.name)
        command = [sys.executable, str(ROOT / "tools/spots/build_spot.py"), str(spots),
                   str(ids), str(SOURCE)]
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
        entries = {entry["id"]: entry for entry in json.loads((spots / "index.json").read_text())}
        if entries["20009"]["room"] == entries["20010"]["room"]:
            failures.append("Nyamu still shares the corrected room with Mutsumi")
        if packaged.read_bytes() != original.read_bytes():
            failures.append("changed Mutsumi's shared room")
        corrected = spots / entries["20009"]["room"] / "room.glb"
        assert not previous.exists(), "left the earlier scene folder in the package"
        assert (spots / entries["20009"]["dir"] / cover.name).read_bytes() == cover.read_bytes(), "lost camera cover"
        first = corrected.read_bytes()
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
        assert corrected.read_bytes() == first, "rebuilding changed the corrected room"
        assert glb_binary(corrected).startswith(glb_binary(original)), "changed source geometry, UVs or atlas pixels"

        for spot in ("20009", "20010"):
            current = catalog[spot]
            cover = ROOT / "data/spots" / current["dir"] / "cover.json"
            shutil.copy(cover, spots / entries[spot]["dir"] / cover.name)
            output = root / (spot + ".png")
            environment = dict(os.environ, BDON_WARMUP="4.5")
            for key in ("NP_NODEPTH", "NP_ONLY"):
                environment.pop(key, None)
            subprocess.run([BINARY, "--snapshot", output, "1920", "1080", spot, "1"], cwd=root,
                           env=environment,
                           check=True, stdout=subprocess.DEVNULL)
            with Image.open(output) as image:
                image = image.convert("RGB")
                probes = [(826, 991), (825, 996), (830, 1000)] if spot == "20009" else []
                for point in probes:
                    red, green, blue = image.getpixel(point)
                    if not (red > 220 and green > 150 and blue > 150):
                        failures.append(f"{spot}: furniture cuts leg at {point}: {(red, green, blue)}")
                if spot == "20009":
                    for point in ((903, 812), (930, 880), (941, 884)):
                        if max(image.getpixel(point)) >= 90:
                            failures.append(f"Nyamu painted over table leg at {point}")
                    assert image.getpixel((850, 725)) == (233, 228, 215), "knee painted over tabletop"
                elif max(image.getpixel((878, 910))) >= 90:
                    failures.append("changed Mutsumi's original support occlusion")
            if spot == "20009":
                # Hide table legs to test chair occlusion independently.
                scene = spots / entries[spot]["dir"] / "spot.json"
                settings = json.loads(scene.read_text())
                raw = original.read_bytes()
                size, = struct.unpack_from("<I", raw, 12)
                nodes = json.loads(raw[20:20 + size])["nodes"]
                for index, node in enumerate(nodes):
                    if node.get("name") in {"obj_table_" + letter for letter in "bcdefghi"}:
                        settings["roomNodes"][index] = False
                scene.write_text(json.dumps(settings))
                subprocess.run([BINARY, "--snapshot", output, "1920", "1080", spot, "1"], cwd=root,
                               env=environment, check=True, stdout=subprocess.DEVNULL)
                with Image.open(output) as image:
                    for point in ((805, 976), (805, 983)):
                        red, green, blue = image.convert("RGB").getpixel(point)
                        if not (red > 220 and green > 150 and blue > 150):
                            failures.append(f"chair cuts Nyamu at {point}: {(red, green, blue)}")
        if failures:
            raise SystemExit("FAIL: " + "; ".join(failures))
    print("PASS: table > Nyamu > chair; tabletop, camera cover and Mutsumi remain intact")


if __name__ == "__main__":
    main()
