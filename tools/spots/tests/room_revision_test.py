"""A changed room must use the GLB its per-node visibility data refers to."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_spot import build_all


def export(root, name, room_bytes, active):
    src = root / name
    spot = src / "spot"
    spot.mkdir(parents=True)
    (spot / "room.glb").write_bytes(room_bytes)
    (spot / "room.json").write_text(json.dumps({"backgroundKey": "Spot/home_003_test/Background/home_003_test"}))
    (spot / "spot.json").write_text(json.dumps({
        "skeletons": [], "spineCharacters": [], "situationSettings": {},
    }))
    (src / "host.json").write_text(json.dumps({"home": {
        "spineCharacters": [], "situation": {"name": name}, "camera": {},
        "roomRoot": {}, "roomNodes": [{"active": x} for x in active],
    }}))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        source, out, ids = root / "source", root / "out", root / "ids.txt"
        export(source, "old", b"old mesh layout", [True])
        export(source, "new", b"new mesh layout", [False, True])
        export(source, "same", b"new mesh layout", [True, False])
        ids.write_text("30001 old\n30002 new\n30003 same\n")
        rows = {r["id"]: r for r in build_all(out, ids, source)}
        assert rows["30001"]["room"] != rows["30002"]["room"], "changed background reused incompatible GLB"
        assert rows["30002"]["room"] == rows["30003"]["room"], "identical new background not shared"
        for i, expected, active in [("30001", b"old mesh layout", [True]), ("30002", b"new mesh layout", [False, True]), ("30003", b"new mesh layout", [True, False])]:
            row = rows[i]
            assert (out / row["room"] / "room.glb").read_bytes() == expected
            assert json.loads((out / row["dir"] / "spot.json").read_text())["roomNodes"] == active
        assert build_all(out, ids, source) == list(rows.values()), "rebuild changed assignments"
    print("room revision: PASS")


if __name__ == "__main__":
    main()
