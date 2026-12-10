"""Render cutout decorations without letting them mask later residents."""
import copy
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from PIL import Image
from room_render_test import write_room, GL_LINEAR, GL_CLAMP_TO_EDGE

BINARY = Path(sys.argv[1]).resolve()
SIZE = 64
GREEN = (0, 255, 0)
RED = (255, 0, 0)
FLOAT = 5126
ZERO = dict(x=0, y=0, z=0)
ONE = dict(x=1, y=1, z=1)


def layers(path, state, back_mode):
    sampler = dict(magFilter=GL_LINEAR, minFilter=GL_LINEAR,
                   wrapS=GL_CLAMP_TO_EDGE, wrapT=GL_CLAMP_TO_EDGE)
    material = dict(alphaMode="MASK", extras=dict(unityRenderState=state))
    write_room(path, material, [(*GREEN, 255), (*RED, 255)], sampler,
               [(0.25, 0.5)] * 4, (0, 1, 2, 0, 2, 3), (1, 1, 1))
    raw = path.read_bytes()
    size, = struct.unpack_from("<I", raw, 12)
    doc = json.loads(raw[20:20 + size])
    data = bytearray(raw[28 + size:])

    # A farther blended card uses the resident pass's read-only depth test.
    points = [-0.5, -0.5, -0.2, 0.5, -0.5, -0.2,
              0.5, 0.5, -0.2, -0.5, 0.5, -0.2]
    for values, count, shape in ((points, 4, "VEC3"), ([0.75, 0.5] * 4, 4, "VEC2")):
        block = struct.pack("<" + "f" * len(values), *values)
        slot = len(doc["bufferViews"])
        doc["bufferViews"].append(dict(buffer=0, byteOffset=len(data), byteLength=len(block)))
        doc["accessors"].append(dict(bufferView=slot, componentType=FLOAT, count=count, type=shape))
        data += block
    material = copy.deepcopy(doc["materials"][0])
    material["alphaMode"] = back_mode
    material.pop("extras")
    material["doubleSided"] = True
    doc["materials"].append(material)
    mesh = copy.deepcopy(doc["meshes"][0])
    mesh["primitives"][0].update(attributes=dict(POSITION=3, TEXCOORD_0=4), material=1)
    doc["meshes"].append(mesh)
    doc["nodes"].append(dict(mesh=1))
    doc["scenes"][0]["nodes"].append(1)
    doc["buffers"][0]["byteLength"] = len(data)
    encoded = json.dumps(doc).encode()
    encoded += b" " * (-len(encoded) % 4)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(encoded) + len(data))
                     + struct.pack("<I4s", len(encoded), b"JSON") + encoded
                     + struct.pack("<I4s", len(data), b"BIN\0") + data)


def fixture(root, name, state, back_mode):
    spots = root / "data/spots"
    scene = spots / name / "1"
    scene.mkdir(parents=True, exist_ok=True)
    situation = dict(originalOffset=ZERO, defaultPositionOffset=dict(ZERO, z=-1), orbitRatio=0,
                     fieldOfView=32, maxLeftShift=0, maxRightShift=0, maxUpShift=0, maxDownShift=0,
                     backgroundPosition=ZERO, backgroundRotation=ZERO, backgroundScale=ONE)
    (scene / "spot.json").write_text(json.dumps(dict(
        name=name, situation=situation, camera=dict(near=0.3, far=100, fieldOfView=32),
        roomRoot=dict(localPosition=ZERO, localRotation=dict(ZERO, w=1), localScale=ONE),
        roomNodes=[True, True], characters=[])))
    (spots / "index.json").write_text(json.dumps([dict(id="1", name=name, band="", room=name,
                                                      dir=name + "/1", characters=[])]))
    layers(scene.parent / "room.glb", state, back_mode)


def main():
    failures = []
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for name, state, back_mode, expected in (
            ("default", {}, "BLEND", GREEN),
            ("writes", dict(zWrite=1), "BLEND", GREEN),
            ("read-only", dict(zWrite=0), "BLEND", RED),
            ("after-writers", dict(zWrite=0), "OPAQUE", GREEN),
        ):
            fixture(root, name, state, back_mode)
            output = root / (name + ".png")
            subprocess.run([BINARY, "--snapshot", output, str(SIZE), str(SIZE), "1", "0"],
                           cwd=root, env=dict(os.environ, BDON_WARMUP="0"), check=True,
                           stdout=subprocess.DEVNULL)
            with Image.open(output) as image:
                actual = image.convert("RGB").getpixel((SIZE // 2, SIZE // 2))
            if actual != expected:
                failures.append(f"{name}: got {actual}, expected {expected}")
    if failures:
        raise SystemExit("FAIL: " + "; ".join(failures))
    print("PASS: cutout depth writes and decoration pass on Metal")


if __name__ == "__main__":
    main()
