"""Independently replay all cofactor lower-bound trees used by subset cuts."""
from itertools import product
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
outputs = truth(N, lambda xs: [int(c == s) for c in labels[sum(v << i for i, v in enumerate(xs))] for s in "PT"])
outputs = sorted({min(t, t ^ MASK) for t in outputs} - {0, *map(lambda x: min(x, x ^ MASK), INPUTS)})
doc = json.loads(Path("exact8/subset_cuts.json").read_text())
seen = set()
for item in doc["cuts"]:
    axes, assignment = tuple(item["axes"]), tuple(item["assignment"])
    if len(axes) not in doc["widths"] or len(axes) != len(assignment) or any(x not in (0, 1) for x in assignment):
        raise ValueError(item)
    if axes in seen or tuple(sorted(axes)) != axes or len(set(axes)) != len(axes):
        raise ValueError(item)
    seen.add(axes)
    fixed = dict(zip(axes, assignment))
    rest = [j for j in range(N) if j not in fixed]
    masks = []
    for output in outputs:
        mask = 0
        for y in range(1 << len(rest)):
            x = sum((fixed[j] if j in fixed else ((y >> rest.index(j)) & 1)) << j for j in range(N))
            mask |= ((output >> x) & 1) << y
        masks.append(mask)
    rows = [[(f >> x) & 1 for f in masks] for x in range(1 << len(rest))]
    bound = validate(rows, item["proof"])
    if bound != item["hidden"] or len(row_targets(rows)) != item["targets"]:
        raise ValueError((axes, assignment, bound, item))
    sibling_bounds = []
    for sibling in product((0, 1), repeat=len(axes)):
        fixed_sibling = dict(zip(axes, sibling))
        masks_sibling = []
        for output in outputs:
            mask = 0
            for y in range(1 << len(rest)):
                x = sum((fixed_sibling[j] if j in fixed_sibling else ((y >> rest.index(j)) & 1)) << j for j in range(N))
                mask |= ((output >> x) & 1) << y
            masks_sibling.append(mask)
        sibling_bounds.append(adaptive(len(rest), normalize(len(rest), masks_sibling))[0])
    if item["hidden"] != max(sibling_bounds):
        raise ValueError((axes, assignment, item["hidden"], sibling_bounds))
if len(seen) != sum(__import__("math").comb(N, w) for w in doc["widths"]):
    raise ValueError("incomplete subset list")
print(f"Verified {len(seen)} cofactor lower-bound certificates")
