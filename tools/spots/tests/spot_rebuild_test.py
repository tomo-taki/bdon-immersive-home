"""A room-patch edit must invalidate the cached Spot build."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[3]
OLDER = 1_000_000
INDEX_TIME = OLDER + 10
NEWER = INDEX_TIME + 10


def run_case(root, changed):
    tools = root / "tools/spots"
    tools.mkdir(parents=True)
    finish = tools / "finish_spots.sh"
    shutil.copy(ROOT / "tools/spots/finish_spots.sh", finish)
    # The finish step also applies cover overrides; they are unrelated to cache invalidation.
    (tools / "cover_overrides.py").write_text("# no-op for isolated fixture\n")
    builder = tools / "build_spot.py"
    builder.write_text("from pathlib import Path\nPath('rebuilt').write_text('yes')\n")
    for path in (builder, tools / "studio_table.py", tools / "office_table.py"):
        path.touch()
        os.utime(path, (OLDER, OLDER))
    scene = root / "data/spots/room/1"
    scene.mkdir(parents=True)
    (scene / "cover.json").write_text("{}")
    index = root / "data/spots/index.json"
    index.write_text(json.dumps([]))
    os.utime(index, (INDEX_TIME, INDEX_TIME))
    ids = root / "data/source/spot_ids.txt"
    ids.parent.mkdir()
    ids.write_text("")
    os.utime(ids, (OLDER, OLDER))
    if changed:
        os.utime(tools / changed, (NEWER, NEWER))
    binary = root / "renderer"
    binary.write_text("#!/bin/sh\nexit 0\n")
    binary.chmod(0o755)
    subprocess.run(["bash", str(finish), str(binary)], check=True, capture_output=True)
    return (root / "rebuilt").exists()


def main():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        assert not run_case(root / "current", None), "rebuilt an unchanged catalog"
        assert run_case(root / "edited", "office_table.py"), "room patch left stale Spot data"
    print("PASS: room patch invalidates the Spot cache only after an edit")


if __name__ == "__main__":
    main()
