"""Exercise the real Spot build with an existing, uncorrected studio cache."""
import json
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ROOM = "home_002_mujica_01_studio_0101"
SOURCE = ROOT / "data/source"
SITUATION = ROOM + "_02"


def read_glb(path):
    content = path.read_bytes()
    size, = struct.unpack_from("<I", content, 12)
    return json.loads(content[20:20 + size]), content[28 + size:]


def positions(room, binary, node):
    primitive, = room["meshes"][node["mesh"]]["primitives"]
    accessor = room["accessors"][primitive["attributes"]["POSITION"]]
    view = room["bufferViews"][accessor["bufferView"]]
    start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    return list(struct.iter_unpack("<3f", binary[start:start + view["byteLength"]]))


def side(a, b, c, p):
    ab, ac, ap = [tuple(v - o for v, o in zip(point, a)) for point in (b, c, p)]
    x, y, z = ab
    u, v, w = ac
    normal = (y * w - z * v, z * u - x * w, x * v - y * u)
    return sum(n * v for n, v in zip(normal, ap))


def write_glb(path, room, binary):
    doc = json.dumps(room).encode()
    doc += b" " * (-len(doc) % 4)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(doc) + len(binary)) +
                     struct.pack("<I4s", len(doc), b"JSON") + doc +
                     struct.pack("<I4s", len(binary), b"BIN\0") + binary)


def main():
    original = SOURCE / SITUATION / "spot/room.glb"
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        source = work / "source" / SITUATION
        shutil.copytree(SOURCE / SITUATION, source)
        export = source / "spot/room.glb"
        model, geometry = read_glb(export)
        model["asset"]["generator"] = "Re-exported studio"
        write_glb(export, model, geometry)

        ids = work / "ids.txt"
        ids.write_text(f"20002 {SITUATION}\n")
        output = work / "spots"
        packaged = output / ROOM / "room.glb"
        packaged.parent.mkdir(parents=True)
        shutil.copy(original, packaged)

        command = [sys.executable, str(ROOT / "tools/spots/build_spot.py"), str(output), str(ids), str(source.parent)]
        subprocess.run(command, check=True)
        room, binary = read_glb(packaged)
        scene = json.loads((packaged.parent / "20002/spot.json").read_text())
        active = {n["name"]: n for n, on in zip(room["nodes"], scene["roomNodes"]) if on}
        top = positions(room, binary, active["obj_table_01"])
        base = positions(room, binary, active["obj_table_02"])

        for a, b, c in ((0, 2, 1), (0, 3, 2)):
            assert all(side(top[a], top[b], top[c], p) < 0 for p in base), "support crosses tabletop"

        first = packaged.read_bytes()
        subprocess.run(command, check=True)
        assert packaged.read_bytes() == first, "rebuilding moved the support again"

        # A replacement tabletop may need its support in the original position.
        edited = bytearray(geometry)
        primitive, = model["meshes"][active["obj_table_01"]["mesh"]]["primitives"]
        attr = model["accessors"][primitive["attributes"]["POSITION"]]
        offset = model["bufferViews"][attr["bufferView"]].get("byteOffset", 0)
        struct.pack_into("<f", edited, offset, top[0][0] + 0.01)
        write_glb(export, model, edited)
        subprocess.run(command, check=True)
        rebuilt, data = read_glb(packaged)
        for name in ("obj_table_01", "obj_table_02"):
            node = active[name]
            assert positions(rebuilt, data, node) == positions(model, edited, node), f"changed replacement {name}"


if __name__ == "__main__":
    main()
