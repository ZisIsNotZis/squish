"""Emit independently replayable cofactor lower bounds for subset cuts."""
from itertools import combinations, product
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aig import tables
from bench import truth
from hidden import adaptive, normalize
from verify_lower import validate, targets as row_targets

N = 7
MASK, INPUTS = tables(N)
labels = Path("models/dyck/oracle8.txt").read_text().splitlines()
rows = truth(N, lambda xs: [int(c == s) for c in labels[sum(v << i for i, v in enumerate(xs))] for s in "PT"])
targets = sorted({min(t, t ^ MASK) for t in rows} - {0, *map(lambda x: min(x, x ^ MASK), INPUTS)})


def cofactor(axes, assignment):
    fixed = dict(zip(axes, assignment))
    rest = [j for j in range(N) if j not in fixed]
    masks = []
    for target in targets:
        mask = 0
        for y in range(1 << len(rest)):
            x = sum((fixed[j] if j in fixed else ((y >> rest.index(j)) & 1)) << j for j in range(N))
            mask |= ((target >> x) & 1) << y
        masks.append(mask)
    masks = normalize(N - len(axes), masks)
    table = [[(mask >> x) & 1 for mask in masks] for x in range(1 << (N - len(axes)))]
    return masks, table


records = []
for width in (2, 3):
    for axes in combinations(range(N), width):
        best = None
        for assignment in product((0, 1), repeat=width):
            masks, table = cofactor(axes, assignment)
            bound, proof = adaptive(N - width, masks)
            if best is None or bound > best["hidden"]:
                proof = json.loads(json.dumps(proof))
                checked = validate(table, proof)
                if checked != bound or len(row_targets(table)) != len(masks):
                    raise ValueError((axes, assignment, checked, bound))
                best = dict(axes=list(axes), assignment=list(assignment), hidden=bound,
                            targets=len(masks), proof=proof)
        records.append(best)

out = dict(source="frozen oracle8", widths=[2, 3], cuts=records)
Path("exact8/subset_cuts.json").write_text(json.dumps(out, indent=2) + "\n")
print({"cuts": len(records), "bounds": {w: sum(1 for r in records if len(r["axes"]) == w) for w in (2, 3)},
       "max_hidden": max(r["hidden"] for r in records)})
