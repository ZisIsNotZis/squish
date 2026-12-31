"""Wider-beam search for a one-gate restriction path; writes a small certificate."""
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from hidden import load, search
from verify_lower import targets, validate

rows = load(15)
path = search(15, rows, width=4096)
proof = {"path": [list(step) for step in path]}
data = {"targets": len(rows), "hidden": len(path), "lower": len(rows) + len(path), "proof": proof,
        "scope": "one-gate restriction rule only; this is weaker than the existing adaptive certificate"}
(ROOT / "lower16" / "beam4096.json").write_text(json.dumps(data, indent=2) + "\n")
# Verify from the original table via the separate row-based checker.
labels = (ROOT / "models/dyck/oracle16.txt").read_text().splitlines()
base = [[c == d for c in row for d in "PT"] for row in labels]
assert len(targets(base)) == data["targets"]
assert validate(base, proof) == data["hidden"]
print(f"verified targets={data['targets']} hidden={data['hidden']} lower={data['lower']}")
