"""Keep Nyamu between the table and chair legs in her scene."""
import copy
from enum import IntEnum
import json
import os
from pathlib import Path
import struct
from tempfile import NamedTemporaryFile

from studio_table import CHUNK_HEADER, GLB_HEADER, POSITION, UV, card_key

OFFICE = "home_002_mujica_04_officelounge_0101"
NYAMU_SPOT = "20009"
NYAMU_ROOM = OFFICE + "_nyamu"
NYAMU_LEG = "Nyamu_leg"
LEG_ORDER = 1
GLB_ALIGNMENT = 4
TRIANGLES = 4
READ_ONLY = 0
CHAIR = "obj_01_chair_a_01"
CHAIR_KEY = "7be5a3c362dd0b1d"
# This atlas row lies below the orange seat; only the black base and legs reach it.
LEG_START = 0.607
FLOAT = 5126
UNSIGNED_INT = 5125
VEC3, VEC2, SCALAR = "VEC3", "VEC2", "SCALAR"
INDEX = struct.Struct("<I")


class _Part(IntEnum):
    body = -1
    legs = 1


def _values(doc, binary, index, layout):
    accessor = doc["accessors"][index]
    view = doc["bufferViews"][accessor["bufferView"]]
    start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    stride = view.get("byteStride", layout.size)
    return [layout.unpack_from(binary, start + i * stride) for i in range(accessor["count"])]


def _clip(vertices, part):
    result = []
    previous = vertices[-1]
    prior = (previous[4] - LEG_START) * part
    for current in vertices:
        side = (current[4] - LEG_START) * part
        if (side >= 0) != (prior >= 0):
            ratio = prior / (prior - side)
            result.append(tuple(a + ratio * (b - a) for a, b in zip(previous, current)))
        if side >= 0:
            result.append(current)
        previous, prior = current, side
    return result


def _part_mesh(doc, binary, primitive, vertices, indices, part):
    points = []
    for offset in range(0, len(indices), 3):
        polygon = _clip([vertices[index] for index in indices[offset:offset + 3]], part)
        for index in range(1, len(polygon) - 1):
            points.extend((polygon[0], polygon[index], polygon[index + 1]))

    result = copy.deepcopy(primitive)
    result["attributes"] = {}
    blocks = (("POSITION", POSITION, FLOAT, VEC3, [v[:3] for v in points]),
              ("TEXCOORD_0", UV, FLOAT, VEC2, [v[3:] for v in points]),
              ("indices", INDEX, UNSIGNED_INT, SCALAR, [(i,) for i in range(len(points))]))
    for name, layout, component, shape, values in blocks:
        view = len(doc["bufferViews"])
        block = b"".join(layout.pack(*value) for value in values)
        doc["bufferViews"].append(dict(buffer=0, byteOffset=len(binary), byteLength=len(block)))
        binary.extend(block)
        index = len(doc["accessors"])
        encoded = [layout.unpack_from(block, i * layout.size) for i in range(len(values))]
        doc["accessors"].append(dict(bufferView=view, componentType=component, count=len(values), type=shape,
                                     min=list(map(min, zip(*encoded))), max=list(map(max, zip(*encoded)))))
        if name == "indices":
            result[name] = index
        else:
            result["attributes"][name] = index
    return result


def patch_chair(data):
    size, kind = CHUNK_HEADER.unpack_from(data, GLB_HEADER.size)
    begin = GLB_HEADER.size + CHUNK_HEADER.size
    doc = json.loads(data[begin:begin + size])
    tail = begin + size
    binary = bytearray(data[tail + CHUNK_HEADER.size:])
    mesh = None
    for node in doc["nodes"]:
        name = node.get("name")
        if name != CHAIR or "mesh" not in node:
            continue
        if any(key in node for key in ("matrix", "rotation", "translation", "scale")):
            continue
        primitives = doc["meshes"][node["mesh"]]["primitives"]
        if len(primitives) != 1 or primitives[0].get("mode", TRIANGLES) != TRIANGLES:
            continue
        primitive = primitives[0]
        if card_key(doc, binary, primitive) == CHAIR_KEY:
            mesh = doc["meshes"][node["mesh"]]
            break
    if mesh is None:
        return data

    primitive, = mesh["primitives"]
    positions = _values(doc, binary, primitive["attributes"]["POSITION"], POSITION)
    uvs = _values(doc, binary, primitive["attributes"]["TEXCOORD_0"], UV)
    indices = [value[0] for value in _values(doc, binary, primitive["indices"], INDEX)]
    vertices = [position + uv for position, uv in zip(positions, uvs)]
    body = _part_mesh(doc, binary, primitive, vertices, indices, _Part.body)
    legs = _part_mesh(doc, binary, primitive, vertices, indices, _Part.legs)

    # Keep seat occlusion for Uika; only the chair legs sit behind Nyamu.
    material = copy.deepcopy(doc["materials"][primitive["material"]])
    material["name"] = material.get("name", "") + "_chair_legs_depth_read"
    material.setdefault("extras", {}).setdefault("unityRenderState", {})["zWrite"] = READ_ONLY
    legs["material"] = len(doc["materials"])
    doc["materials"].append(material)
    mesh["primitives"] = [body, legs]
    doc["buffers"][0]["byteLength"] = len(binary)

    encoded = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode()
    encoded += b" " * (-len(encoded) % GLB_ALIGNMENT)
    magic, version, _ = GLB_HEADER.unpack_from(data)
    length = GLB_HEADER.size + CHUNK_HEADER.size * 2 + len(encoded) + len(binary)
    return (GLB_HEADER.pack(magic, version, length) + CHUNK_HEADER.pack(len(encoded), kind)
            + encoded + CHUNK_HEADER.pack(len(binary), b"BIN\0") + binary)


def office_room(source: Path, target: Path, shared: Path):
    original = source.read_bytes()
    # Remove the earlier shared correction, including cached builds.
    _write_room(source, shared, original)
    if target != shared:
        _write_room(source, target, patch_chair(original))


def _write_room(source: Path, target: Path, result: bytes):
    if target.is_file() and target.read_bytes() == result:
        return

    target.parent.mkdir(parents=True, exist_ok=True)
    pending = NamedTemporaryFile(dir=target.parent, delete=False)
    try:
        with pending:
            pending.write(result)
            os.fchmod(pending.fileno(), source.stat().st_mode & 0o777)
        os.replace(pending.name, target)
    finally:
        Path(pending.name).unlink(missing_ok=True)
