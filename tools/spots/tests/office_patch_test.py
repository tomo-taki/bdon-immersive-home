"""Keep the lounge correction scoped to the verified, unchanged table."""
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/spots"))
from office_table import patch_chair

SOURCE = ROOT / "data/source/home_002_mujica_04_officelounge_0101_01/spot/room.glb"
POSITION = struct.Struct("<f")


def unpack(data):
    size, = struct.unpack_from("<I", data, 12)
    return json.loads(data[20:20 + size]), data[28 + size:], 28 + size


def main():
    original = SOURCE.read_bytes()
    updated = patch_chair(original)
    source, binary, binary_offset = unpack(original)
    doc, corrected, _ = unpack(updated)
    assert corrected.startswith(binary), "changed source geometry, UVs or atlas pixels"
    assert patch_chair(updated) == updated, "correction is not idempotent"
    changed = []
    for node in doc["nodes"]:
        if "mesh" not in node:
            continue
        for primitive in doc["meshes"][node["mesh"]]["primitives"]:
            material = doc["materials"][primitive["material"]]
            state = material.get("extras", {}).get("unityRenderState", {})
            if state.get("zWrite") == 0 and material.get("alphaMode") == "MASK":
                changed.append(node["name"])
    assert changed == ["obj_01_chair_a_01"], changed
    chair = next(node for node in doc["nodes"] if node.get("name") == "obj_01_chair_a_01")
    body, legs = doc["meshes"][chair["mesh"]]["primitives"]
    for primitive in (body, legs):
        attr = doc["accessors"][primitive["attributes"]["TEXCOORD_0"]]
        view = doc["bufferViews"][attr["bufferView"]]
        start = view.get("byteOffset", 0) + attr.get("byteOffset", 0)
        rows = [struct.unpack_from("<2f", corrected, start + i * 8)[1] for i in range(attr["count"])]
        if primitive is body:
            assert max(rows) <= 0.607 + 1e-7, "chair body crosses into the leg strip"
        else:
            assert min(rows) >= 0.607 - 1e-7, "chair seat lost depth writes"
    for node in source["nodes"]:
        if node.get("name", "").startswith("obj_table_"):
            assert doc["meshes"][node["mesh"]] == source["meshes"][node["mesh"]], "changed a table"

    # Replaced geometry needs a fresh review, including replacements to the tabletop.
    for name in ("obj_01_chair_a_01",):
        node = next(node for node in source["nodes"] if node.get("name") == name)
        primitive, = source["meshes"][node["mesh"]]["primitives"]
        accessor = source["accessors"][primitive["attributes"]["POSITION"]]
        view = source["bufferViews"][accessor["bufferView"]]
        offset = binary_offset + view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
        edited = bytearray(original)
        coordinate, = POSITION.unpack_from(edited, offset)
        POSITION.pack_into(edited, offset, coordinate + 0.01)
        assert patch_chair(edited) == edited, f"changed replacement {name}"
    assert SOURCE.read_bytes() == original, "changed the game source"
    print("PASS: lounge correction scope, replacement guard and immutable source")


if __name__ == "__main__":
    main()
