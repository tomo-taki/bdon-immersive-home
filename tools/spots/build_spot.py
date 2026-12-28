#!/usr/bin/env python3
"""Package Home Spot situations for the wallpaper's web renderer.

Input: folders written by export_spot.py (one per situation of the local
catalog) holding host.json and spot/{room.glb, room.json, spot.json, spine/*}.
Output (<out_dir>):
  index.json                      [{id, name, band, room, dir, characters}]
  <room>/room.glb                 shared by situations with identical room GLBs
  <room>_rev_<hash>/room.glb      changed background, matching its own node order
  <room>/<spotId>/spot.json       trimmed scene description (see below)
  <room>/<spotId>/<spine files>

spot.json (Unity world space, left-handed, column-major matrices):
  situation  SpotSituationSettings (camera offsets, fov, drag limits, background TRS)
  camera     near / far / fieldOfView
  roomRoot   baked root transform of the background prefab
  roomNodes  per glb node: active after the situation's Prepare
  characters [{name, skeleton, atlas, scale, world, animation, loop, order}]

Usage: build_spot.py <out_dir> <spot_ids.txt> <source_root>
spot_ids.txt lines: "<spotId> <situation>", folders of <source_root>.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

from studio_table import STUDIO, studio_room
from office_table import OFFICE, NYAMU_ROOM, NYAMU_SPOT, NYAMU_LEG, LEG_ORDER, office_room

# Situation prefix home_00N_* (or home_volume_00N_*) -> band.
BANDS = {1: "MyGO!!!!!", 2: "Ave Mujica", 3: "夢限大みゅーたいぷ", 4: "millsage", 5: "一家Dumb Rock!"}

# Cached exports omit two animation links. Preserve each active child
# renderer's own Unity transform and sorting order until re-export.
CHILD_RENDERERS = {
    ("home_004_millsage_02_garage_0101_01", "Hotaru_back",
     "04_millsage_01_garage_01_hotaru_back_SkeletonData"): (2, (
        0.056548330932855606, 0.0, 0.0, 0.0,
        0.0, 0.056703340262174606, 0.0, 0.0,
        0.0, 0.0, 0.055467113852500916, 0.0,
        -1.8482999801635742, 1.6021000146865845, 5.000999927520752, 1.0,
    )),
    ("home_004_millsage_02_cafe_0101_03", "Hotaru_back_2",
     "04_millsage_02_cafe_03_hotaru_back_2_SkeletonData"): (1, (
        0.054123301059007645, 0.0, 0.0, 0.0,
        0.0, 0.056334292124656876, 0.020047016404478233, 0.0,
        0.0, -0.018145525952692147, 0.05099089755551619, 0.0,
        -1.6808099746704102, 1.6948399543762207, 5.0772199630737305, 1.0,
    )),
}


def resolve_skeleton(char: dict, skeletons: dict):
    """spineCharacters[].skeletonData, or the skeleton named after the object when it is null."""
    if char.get("skeletonData") in skeletons:
        return skeletons[char["skeletonData"]]
    suffix = "_" + char["path"].split("/")[-1].lower() + "_SkeletonData"
    return next((s for name, s in skeletons.items() if name.lower().endswith(suffix.lower())), None)


def build(spot_id: str, src: Path, out: Path) -> dict | None:
    spot_dir = src / "spot"
    spot = json.loads((spot_dir / "spot.json").read_text())
    home = json.loads((src / "host.json").read_text())["home"]
    room = json.loads((spot_dir / "room.json").read_text())["backgroundKey"].split("/")[1]
    source_room = room
    if room == OFFICE and spot_id == NYAMU_SPOT:
        room = NYAMU_ROOM

    # The same background key can refer to changed geometry across game releases.
    # roomNodes are positional, so sharing a different GLB silently hides meshes.
    # Keep the original room and its existing Spots intact; share revisions only
    # when the exported GLB is byte-identical.
    if source_room not in (STUDIO, OFFICE):
        room_file = out / room / "room.glb"
        if room_file.exists():
            incoming = (spot_dir / "room.glb").read_bytes()
            if incoming != room_file.read_bytes():
                room = f"{room}_rev_{hashlib.sha256(incoming).hexdigest()[:16]}"
                revision_file = out / room / "room.glb"
                if revision_file.exists() and revision_file.read_bytes() != incoming:
                    raise ValueError(f"room revision content mismatch: {room}")
    target = out / room / spot_id
    previous = out / source_room / spot_id
    if room != source_room and previous.is_dir() and not target.exists():
        # Preserve camera coverage for the existing office split only.
        # A changed GLB requires measuring coverage against the new geometry.
        target.parent.mkdir(parents=True, exist_ok=True)
        previous.rename(target)
        if source_room not in (STUDIO, OFFICE):
            (target / "cover.json").unlink(missing_ok=True)
    target.mkdir(parents=True, exist_ok=True)
    skeletons = {s["name"]: s for s in spot["skeletons"]}
    order = {c["path"]: c["sortingOrder"] for c in home["spineCharacters"]}

    by_name = {c["path"].split("/")[-1]: c for c in spot["spineCharacters"]}
    characters, skipped = [], []
    for char in spot["spineCharacters"]:
        name = char["path"].split("/")[-1]
        skel = resolve_skeleton(char, skeletons)
        files = [skel["skeleton"], *skel["atlases"]] if skel else []
        world = char.get("world")
        child = skel and CHILD_RENDERERS.get((src.name, name, skel["name"]))
        if not world and child:
            order[char["path"]], world = child

        # Fall back to the owner only when no child transform is available.
        base = re.sub(r"_back(_\d+)?$", "", name)
        owner = by_name.get(base) if base != name else None
        if not world and skel and owner and owner.get("world"):
            world = owner["world"]
            order[char["path"]] = order.get(owner["path"], 0) - 1
            print(f"  {name}: world missing in export, using {base}'s")
        # No world matrix: the object is inactive in this situation and never drawn.
        if not world or not skel or not all((spot_dir / "spine" / f).exists() for f in files):
            skipped.append(name)
            continue
        for file in files:
            shutil.copy(spot_dir / "spine" / file, target / file)
        # Empty _animationName = SkeletonAnimation shows the setup pose (Unity behaviour).
        anim = char.get("animation") or {"_animationName": "home_start", "loop": 0}
        draw_order = order.get(char["path"], 0)
        if room == NYAMU_ROOM and name == NYAMU_LEG:
            # Draw after Uika's chair/shadow layer, while retaining room depth tests.
            draw_order = LEG_ORDER
        characters.append({
            "name": name,
            "skeleton": skel["skeleton"],
            "atlas": skel["atlases"][0],
            "scale": skel["scale"],
            "world": world,
            "animation": anim["_animationName"] or None,
            # home_start is a one-shot entrance. The only looped one
            # (50007 Chieri_shadow) fades in from alpha 0, so looping it
            # blinked the shadow every 1.78 s over the pillar.
            "loop": bool(anim["loop"]) and anim["_animationName"] != "home_start",
            "order": draw_order,
        })

    # Atlas pages (PNG) named inside each atlas.
    for atlas in {c["atlas"] for c in characters}:
        for line in (target / atlas).read_text().splitlines():
            if line.strip().endswith(".png"):
                shutil.copy(spot_dir / "spine" / line.strip(), target / line.strip())

    scene = {
        "name": home["situation"]["name"],
        "situation": spot["situationSettings"],
        "camera": home["camera"],
        "roomRoot": home["roomRoot"],
        "roomNodes": [node["active"] for node in home["roomNodes"]],
        "characters": characters,
    }
    (target / "spot.json").write_text(json.dumps(scene))

    room_file = out / room / "room.glb"
    if room == STUDIO:
        studio_room(spot_dir / "room.glb", room_file)
    elif source_room == OFFICE:
        office_room(spot_dir / "room.glb", room_file, out / OFFICE / "room.glb")
    elif not room_file.exists():
        shutil.copy(spot_dir / "room.glb", room_file)

    names = spot.get("name") or {}
    # A scene may use a shared room (home_000_...); the situation, not the
    # background asset, identifies its owning band. The master Spot ID is
    # a fallback for older cached exports without a canonical situation key.
    owner = re.match(r"^home_(?:volume_)?(\d{3})_", scene["name"])
    band_id = int(owner.group(1)) if owner else int(spot_id) // 10000
    band = BANDS.get(band_id, "")
    note = f" (skipped: {', '.join(skipped)})" if skipped else ""
    print(f"{spot_id} {room}: {len(characters)} characters{note}")
    return {
        "id": spot_id,
        "name": names.get("korean") or names.get("japanese") or scene["name"],
        "band": band,
        "room": room,
        "dir": f"{room}/{spot_id}",
        "characters": [c["name"] for c in characters],
    }


def build_all(out: Path, ids_file: Path, root: Path) -> list[dict]:
    """Every Spot of `ids_file` into `out`, and its index.json."""
    out.mkdir(parents=True, exist_ok=True)
    index = []
    for line in ids_file.read_text().split("\n"):
        if not line.strip():
            continue
        spot_id, folder = line.split()
        entry = build(spot_id, root / folder, out)
        if entry:
            index.append(entry)
    index.sort(key=lambda e: int(e["id"]))
    (out / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1))
    print(f"{len(index)} situations")
    return index


def main() -> None:
    build_all(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))


if __name__ == "__main__":
    main()
