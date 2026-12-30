"""Compare actual renderer output to explicitly masked shrine room nodes."""
import json, os, pathlib, re, shutil, struct, subprocess, sys, tempfile
from PIL import Image, ImageChops
BINARY = pathlib.Path(sys.argv[1]).resolve()
ROOT = pathlib.Path(__file__).resolve().parents[2]
source = ROOT / "data/spots"
room = "home_000_01_shrine_0201"
ids = ["30010", "40009"]
with (source / room / "room.glb").open("rb") as f:
    f.read(12)
    size, _ = struct.unpack("<II", f.read(8))
    gltf = json.loads(f.read(size))
mob = {i for i, node in enumerate(gltf["nodes"]) if re.fullmatch(r"(?:01|02)_mob_[a-z](?:_\d+)?", node.get("name", ""))}
assert len(mob) == 18, mob
def diff(a, b):
    pixels = ImageChops.difference(Image.open(a).convert("RGB"), Image.open(b).convert("RGB")).getdata()
    return sum(max(p) > 8 for p in pixels)
with tempfile.TemporaryDirectory() as tmp:
    tmp = pathlib.Path(tmp)
    for masked in (False, True):
        d = tmp / ("masked" if masked else "original")
        spots = d / "data/spots"
        (spots / room).mkdir(parents=True)
        (spots / room / "room.glb").symlink_to(source / room / "room.glb")
        index = [e for e in json.loads((source / "index.json").read_text()) if e["id"] in ids]
        (spots / "index.json").write_text(json.dumps(index))
        for ident in ids:
            src = source / room / ident
            target = spots / room / ident
            target.mkdir()
            for f in src.iterdir():
                if f.name != "spot.json":
                    (target / f.name).symlink_to(f)
            obj = json.loads((src / "spot.json").read_text())
            assert sum(obj["roomNodes"][i] for i in mob) > 0
            if masked:
                for i in mob: obj["roomNodes"][i] = False
            (target / "spot.json").write_text(json.dumps(obj))
    def shot(ident, chars, remove, masked):
        d = tmp / ("masked" if masked else "original")
        out = tmp / f"{ident}-{chars}-{remove}-{masked}.png"
        env = {**os.environ, "BDON_WARMUP": "4.5", "BDON_REMOVE_MOBS": str(int(remove))}
        subprocess.run([str(BINARY), "--snapshot", str(out), "960", "540", ident, str(int(chars))],
                       cwd=d, env=env, check=True, capture_output=True)
        return out
    for ident in ids:
        visible = shot(ident, True, False, False)
        hidden = shot(ident, True, True, False)
        expected = shot(ident, True, False, True)
        off = shot(ident, False, False, False)
        off_expected = shot(ident, False, False, True)
        off_remove = shot(ident, False, True, False)
        assert diff(visible, expected) > 100, "fixture must show actual crowd"
        assert diff(hidden, expected) <= 20, f"{ident}: mob switch did not match masked room"
        assert diff(off, off_expected) <= 20, f"{ident}: characters off retains mob"
        assert diff(off, off_remove) <= 20, f"{ident}: master-off overrides mob option"
        assert diff(hidden, off) > 100, f"{ident}: band members should remain with mob off"
        print(f"{ident}: all four combinations PASS")
