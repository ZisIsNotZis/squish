"""A sound distinct-output lower bound using separating input witnesses."""
import json
from pathlib import Path
from tiny import oracle
from aig import read

def bound(n,layers):
    rows = [[0]*n,[1]*n]
    for i in range(n):
        for base in (0,1):
            row = [base]*n
            row[i] ^= 1
            rows.append(row)
    # Witnesses suffice to prove differences, never to assert equivalence.
    for j in (0,1):
        for i in range(2,n):
            row = [0]*n
            row[i] = row[j] = 1
            rows.append(row)
    def canonical(col):
        return tuple(x^col[0] for x in col)
    free = {canonical(c) for c in zip(*rows)} | {(0,)*len(rows)}
    outputs = {canonical(c) for c in zip(*(oracle(row,layers) for row in rows))}
    lower = len(outputs-free)
    root = Path(f"results/tiny{n}x{layers}")
    best = "abc" if layers==1 else "priority_sat"
    upper = len(read(root/(best+".aag"))[0].nodes)
    if lower>upper:
        raise ValueError("contradictory bounds")
    (root/"bounds.json").write_text(json.dumps(dict(lower=lower,upper=upper,circuit=best,
        witnesses=["".join(map(str,row)) for row in rows]),indent=2))
    print(n,layers,lower,upper)

if __name__=="__main__":
    bound(8,1)
    for n in (8,16,32):
        bound(n,2)
