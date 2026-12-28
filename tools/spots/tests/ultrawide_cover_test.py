"""Only the 1.4 yard's clamped 32:9 sample needs an extra crop."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

script = Path(__file__).resolve().parents[1] / "cover_overrides.py"
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    rows=[{"id":"50009","dir":"room/50009"},{"id":"50008","dir":"room/50008"}]
    (root/"index.json").write_text(json.dumps(rows))
    for row in rows:
        p=root/row["dir"]
        p.mkdir(parents=True)
        (p/"cover.json").write_text(json.dumps({"aspects":[1.7778,2.6667,3.5556],"zoom":[.9,.85,.7]}))
    subprocess.run([sys.executable,str(script),str(root)],check=True)
    assert json.loads((root/"room/50009/cover.json").read_text())["zoom"]==[.9,.85,.75,.70,.63]
    assert json.loads((root/"room/50008/cover.json").read_text())["zoom"]==[.9,.85,.7]
    subprocess.run([sys.executable,str(script),str(root)],check=True)
    assert json.loads((root/"room/50009/cover.json").read_text())["zoom"]==[.9,.85,.75,.70,.63]
print("32:9 yard coverage override: PASS")
