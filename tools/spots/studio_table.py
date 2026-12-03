"""Trim the intersecting corner of the Mujica studio's table support cards."""
import hashlib
import json
import os
import struct
from pathlib import Path
from tempfile import NamedTemporaryFile

STUDIO = "home_002_mujica_01_studio_0101"
GLB_HEADER = struct.Struct("<4sII")
CHUNK_HEADER = struct.Struct("<I4s")
POSITION = struct.Struct("<3f")
UV = struct.Struct("<2f")

# Each support is paired with its own tabletop in the four studio variants.
VERIFIED_PAIRS = {
    "5ef538b174abc85a": "ac1b1e3aff7f2402",
    "4c9eb7af0ebba6b2": "778cbcdaf14dd252",
    "3b15cfbe1a6d3f42": "d0936ff62bdf348b",
    "9e1f6ad6aac67405": "83b4683572a68474"
}

# All four exported copies have the same cut. The upper left corner extends
# 12.58% of its edge past the tabletop; trim 13% to clear both top triangles.
CORNER_TRIM = 0.13
UPPER_LEFT = 1
LOWER_LEFT = 0


def trim_corner(doc, binary, attr, layout):
    view = doc["bufferViews"][attr["bufferView"]]
    start = view.get("byteOffset", 0) + attr.get("byteOffset", 0)
    stride = view.get("byteStride", layout.size)
    points = [layout.unpack_from(binary, start + i * stride) for i in range(attr["count"])]
    upper, lower = points[UPPER_LEFT], points[LOWER_LEFT]

    # Interpolate position and UV along the same edge to retain the artwork.
    updated = [u + CORNER_TRIM * (v - u) for u, v in zip(upper, lower)]
    layout.pack_into(binary, start + UPPER_LEFT * stride, *updated)
    points[UPPER_LEFT] = layout.unpack_from(binary, start + UPPER_LEFT * stride)
    if "min" in attr:
        attr["min"] = list(map(min, zip(*points)))
        attr["max"] = list(map(max, zip(*points)))


def card_key(doc, binary, primitive):
    # Identify baked geometry, independent of atlas changes, JSON and buffer offsets.
    digest = hashlib.sha256()
    attrs = primitive.get("attributes", {})
    if not {"POSITION", "TEXCOORD_0"} <= attrs.keys() or "indices" not in primitive:
        return None
    for index, width in ((attrs["POSITION"], POSITION.size), (attrs["TEXCOORD_0"], UV.size),
                         (primitive["indices"], struct.calcsize("<I"))):
        attr = doc["accessors"][index]
        if "bufferView" not in attr or "sparse" in attr:
            return None
        view = doc["bufferViews"][attr["bufferView"]]
        start = view.get("byteOffset", 0) + attr.get("byteOffset", 0)
        stride = view.get("byteStride", width)
        digest.update(f'{attr["type"]}/{attr["componentType"]}/{attr["count"]}/'.encode())
        for i in range(attr["count"]):
            begin = start + i * stride
            digest.update(binary[begin:begin + width])
    return digest.hexdigest()[:16]


def trim_table(data):
    offset = GLB_HEADER.size
    length, kind = CHUNK_HEADER.unpack_from(data, offset)
    offset += CHUNK_HEADER.size
    doc = json.loads(data[offset:offset + length])
    bin_header = offset + length
    binary = bytearray(data[bin_header + CHUNK_HEADER.size:])

    cards = {}
    for node in doc["nodes"]:
        if node.get("name") not in ("obj_table_01", "obj_table_02") or "mesh" not in node:
            continue
        if any(key in node for key in ("matrix", "rotation", "translation", "scale")):
            continue
        primitives = doc["meshes"][node["mesh"]]["primitives"]
        if len(primitives) == 1 and primitives[0].get("mode", 4) == 4:
            primitive = primitives[0]
            cards[card_key(doc, binary, primitive)] = primitive

    changed = False
    for support, top in VERIFIED_PAIRS.items():
        if support not in cards or top not in cards:
            continue
        attrs = cards[support]["attributes"]
        for key, layout in (("POSITION", POSITION), ("TEXCOORD_0", UV)):
            trim_corner(doc, binary, doc["accessors"][attrs[key]], layout)
        changed = True
    if not changed:
        return data

    encoded = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode()
    encoded += b" " * (-len(encoded) % 4)
    json_head = CHUNK_HEADER.pack(len(encoded), kind)
    bin_head = data[bin_header:bin_header + CHUNK_HEADER.size]
    length = GLB_HEADER.size + len(json_head) + len(encoded) + len(bin_head) + len(binary)
    return b"".join((GLB_HEADER.pack(b"glTF", 2, length), json_head, encoded, bin_head, binary))


def studio_room(source: Path, target: Path):
    result = trim_table(source.read_bytes())
    if target.is_file() and target.read_bytes() == result:
        return

    # Readers may still be loading the previous room.
    pending = NamedTemporaryFile(dir=target.parent, delete=False)
    try:
        with pending:
            pending.write(result)
            os.fchmod(pending.fileno(), source.stat().st_mode & 0o777)
        os.replace(pending.name, target)
    finally:
        Path(pending.name).unlink(missing_ok=True)
