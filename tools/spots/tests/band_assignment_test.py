"""A shared background must not determine the owning band's settings group."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_spot import build_all


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        source, out, ids = root / "source", root / "out", root / "ids.txt"
        fixtures = [
            ("30010", "home_003_yumemita_01_shrine_0201_01", "夢限大みゅーたいぷ"),
            ("40009", "home_004_millsage_01_shrine_0201_02", "millsage"),
            ("20008", "home_volume_002_mujica_01_sterm_0203", "Ave Mujica"),
        ]
        for _, name, _ in fixtures:
            src = source / name
            spot = src / "spot"
            spot.mkdir(parents=True)
            (spot / "room.glb").write_bytes(b"shared room")
            (spot / "room.json").write_text(json.dumps({"backgroundKey": "Spot/home_000_test/Background/home_000_test"}))
            (spot / "spot.json").write_text(json.dumps({"skeletons": [], "spineCharacters": [], "situationSettings": {}}))
            (src / "host.json").write_text(json.dumps({"home": {
                "spineCharacters": [], "situation": {"name": name}, "camera": {}, "roomRoot": {},
                "roomNodes": [{"active": True}],
            }}))
        ids.write_text("".join(f"{i} {name}\n" for i, name, _ in fixtures))
        rows = {r["id"]: r for r in build_all(out, ids, source)}
        assert len({r["room"] for r in rows.values()}) == 1
        for i, _, expected in fixtures:
            assert rows[i]["band"] == expected, f"{i}: expected {expected}, got {rows[i]['band']!r}"
    print("shared room band assignment: PASS")


if __name__ == "__main__":
    main()
