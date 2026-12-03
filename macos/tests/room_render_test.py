"""Draw synthetic room cards through the macOS snapshot entry point."""

import io
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from PIL import Image

SIZE = 64
MAGENTA = (255, 0, 255)
GREEN = (0, 255, 0)
GL_FLOAT = 5126
GL_UNSIGNED_SHORT = 5123
GL_NEAREST = 9728
GL_LINEAR = 9729
GL_LINEAR_MIPMAP_LINEAR = 9987
GL_REPEAT = 10497
GL_CLAMP_TO_EDGE = 33071
UV = [(0, 0), (1, 0), (1, 1), (0, 1)]
BINARY = Path(sys.argv[1]).resolve()


def write_room(path, material, pixels, sampler, uv, indices, scale, sampler_index=0):
    if isinstance(pixels, Image.Image):
        image = pixels
    else:
        image = Image.new("RGBA", (len(pixels), 1))
        image.putdata(pixels)
    png = io.BytesIO()
    image.save(png, format="PNG")

    vertices = [-0.5, -0.5, 0, 0.5, -0.5, 0, 0.5, 0.5, 0, -0.5, 0.5, 0]
    blocks = [struct.pack("<12f", *vertices), struct.pack("<8f", *(n for pt in uv for n in pt)),
              struct.pack("<6H", *indices), png.getvalue()]
    views, data = [], bytearray()
    for block in blocks:
        views.append({"buffer": 0, "byteOffset": len(data), "byteLength": len(block)})
        data += block
        data += bytes(-len(data) % 4)

    gltf = {
        "asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "scale": scale}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "TEXCOORD_0": 1},
                                    "indices": 2, "material": 0}]}],
        "materials": [dict(material, pbrMetallicRoughness={"baseColorTexture": {"index": 0}})],
        "images": [{"bufferView": 3, "mimeType": "image/png"}],
        "textures": [{"source": 0, "sampler": sampler_index}], "samplers": [sampler],
        "buffers": [{"byteLength": len(data)}], "bufferViews": views,
        "accessors": [{"bufferView": i, "componentType": kind, "count": count, "type": shape}
                      for i, (kind, count, shape) in enumerate(
                          [(GL_FLOAT, 4, "VEC3"), (GL_FLOAT, 4, "VEC2"), (GL_UNSIGNED_SHORT, 6, "SCALAR")])],
    }
    header = json.dumps(gltf).encode()
    header += b" " * (-len(header) % 4)
    path.write_bytes(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(header) + len(data),
                                 len(header), b"JSON") + header
                     + struct.pack("<I4s", len(data), b"BIN\0") + data)


def check(root):
    spots = root / "data/spots"
    scene = spots / "room/1"
    scene.mkdir(parents=True)
    zero = dict(x=0, y=0, z=0)
    one = dict(x=1, y=1, z=1)
    (spots / "index.json").write_text(json.dumps([dict(id="1", name="test", dir="room/1",
                                                        room="room", band="", characters=[])]))
    situation = dict(originalOffset=zero, defaultPositionOffset=dict(zero, z=-1), orbitRatio=0,
                     fieldOfView=32, maxLeftShift=0, maxRightShift=0, maxUpShift=0, maxDownShift=0,
                     backgroundPosition=zero, backgroundRotation=zero, backgroundScale=one)
    (scene / "spot.json").write_text(json.dumps(dict(
        name="test", situation=situation, camera=dict(near=0.3, far=100, fieldOfView=32),
        roomRoot=dict(localPosition=zero, localRotation=dict(zero, w=1), localScale=one),
        roomNodes=[True], characters=[])))
    sampler = dict(magFilter=GL_LINEAR, minFilter=GL_LINEAR, wrapS=GL_CLAMP_TO_EDGE, wrapT=GL_CLAMP_TO_EDGE)
    forward = (0, 1, 2, 0, 2, 3)
    backward = (2, 1, 0, 3, 2, 0)

    def draw(material, pixels=((*GREEN, 192),), *, uv=UV, sampling=sampler,
             indices=forward, scale=(1, 1, 1), flat="1"):
        write_room(scene.parent / "room.glb", material, pixels, sampling, uv, indices, scale)
        path = root / "out.png"
        subprocess.run([BINARY, "--snapshot", path, str(SIZE), str(SIZE), "1", "0"], cwd=root,
                       env=dict(os.environ, BDON_FLAT=flat, NP_TEXTURE="private", BDON_WARMUP="0"),
                       check=True, stdout=subprocess.DEVNULL)
        with Image.open(path) as out:
            return out.convert("RGB")

    def center(*args, **kwargs):
        return draw(*args, **kwargs).getpixel((SIZE // 2, SIZE // 2))

    mask = dict(alphaMode="MASK", alphaCutoff=0.86)
    opaque = dict(alphaMode="OPAQUE")
    cases = {
        "camera background": center(mask, [(*GREEN, 0)], flat="0") == (0, 0, 0),
        "authored mask cutoff": center(mask) == MAGENTA,
        "default mask cutoff": center(dict(alphaMode="MASK")) == GREEN,
        "opaque ignores alpha": center(opaque, [(*GREEN, 0)]) == GREEN,
        "blend ignores mesh name": center(dict(alphaMode="BLEND")) not in (GREEN, MAGENTA),
        "legacy transparent suffix": center(dict(name="old_transparent")) not in (GREEN, MAGENTA),
        "front face": center(opaque) == GREEN,
        "back face": center(opaque, indices=backward) == MAGENTA,
        "double sided": center(dict(opaque, doubleSided=True), indices=backward) == GREEN,
        "mirrored front face": center(opaque, scale=(-1, 1, 1)) == GREEN,
    }
    # Full exports omit alphaMode for opaque surfaces, regardless of their names.
    source = dict(name="wall_transparent", extras=dict(unityRenderState=dict(cull=2)))
    shader = dict(name="wall_material", extras=dict(unityShader="Universal Render Pipeline/Lit"))
    transparent_texel = [(*GREEN, 0)]
    cases["authored opaque suffix"] = center(source, transparent_texel) == GREEN
    cases["authored shader culls back"] = center(shader) == GREEN and center(shader, indices=backward) == MAGENTA
    cases["explicit double sided overrides Unity"] = center(dict(source, doubleSided=True), transparent_texel,
                                                            indices=backward) == GREEN
    cases["explicit alpha overrides suffix"] = center(dict(source, alphaMode="MASK", alphaCutoff=0.86)) == MAGENTA

    colors = [(*GREEN, 255), (0, 0, 255, 255)]
    rows = Image.new("RGBA", (1, 2))
    rows.putdata(colors)
    opaque_rows, mask_rows = draw(opaque, rows), draw(mask, rows)
    cases["opaque atlas orientation"] = all(opaque_rows.getpixel((0, y)) == mask_rows.getpixel((0, y))
                                            for y in (0, SIZE - 1))
    cases["clamp at edge"] = center(opaque, colors, uv=[(1.25, 0.5)] * 4) == (0, 0, 255)
    nearest = dict(sampler, magFilter=GL_NEAREST, wrapS=GL_REPEAT)
    cases["nearest repeat"] = center(opaque, colors, uv=[(1.45, 0.5)] * 4,
                                     sampling=nearest) == GREEN
    # Minifying a striped atlas uses mip levels only when the sampler requests them.
    stripes = colors * 32
    tiled_uv = [(0, 0), (12, 0), (12, 1), (0, 1)]
    tiled = dict(sampler, wrapS=GL_REPEAT)
    no_mips = draw(opaque, stripes, uv=tiled_uv, sampling=tiled)
    with_mips = draw(opaque, stripes, uv=tiled_uv, sampling=dict(tiled, minFilter=GL_LINEAR_MIPMAP_LINEAR))
    cases["authored minification"] = no_mips.tobytes() != with_mips.tobytes()

    # A slanted mask edge inside a fully covered quad needs subpixel alpha tests.
    edge = draw(mask, [(*GREEN, 0), (*GREEN, 255)], uv=[(0, 0), (1, 0), (1.5, 1), (0.5, 1)])
    cases["subpixel cutout coverage"] = any(32 < p < 224 for p in edge.getchannel("G").tobytes())

    write_room(scene.parent / "room.glb", mask, colors, sampler, UV, forward, (1, 1, 1), sampler_index=1)
    invalid = subprocess.run([BINARY, "--snapshot", root / "invalid.png", "64", "64", "1", "0"],
                             cwd=root, capture_output=True)
    cases["invalid sampler reports a load error"] = invalid.returncode == 1 and b"snapshot failed:" in invalid.stderr
    failures = [name for name, passed in cases.items() if not passed]
    if failures:
        raise SystemExit("FAIL: " + ", ".join(failures))
    print("PASS: room alpha, sampler and face culling on Metal")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        check(Path(directory))
