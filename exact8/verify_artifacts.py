"""Check exact8 AAG candidates on every assignment of the frozen oracle."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aig import verify
from bench import truth

labels = Path("models/dyck/oracle8.txt").read_text().splitlines()
if len(labels) != 128 or any(len(row) != 7 for row in labels):
    raise ValueError("unexpected frozen oracle shape")
expected = truth(7, lambda xs: [int(c == s) for c in labels[sum(v << i for i, v in enumerate(xs))] for s in "PT"])
for name in sys.argv[1:] or ("exact8/prefix.aag", "exact8/prefix_abc.aag"):
    result = verify(name, 7, expected)
    print(name, result)
    if result["mismatches"]:
        raise ValueError(result)
