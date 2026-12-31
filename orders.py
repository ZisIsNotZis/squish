"""All 8! variable orders, using symmetry only for caching cofactor tables."""
import json
import itertools
import time
from pathlib import Path
from collections import Counter
from aig import bdd,verify


def search(path):
    expected = [int(x,16) for x in json.loads((path/"oracle.json").read_text())]
    start = time.perf_counter()
    best = None
    hist = Counter()
    with (path/"orders.csv").open("w") as f:
        print("order,ands",file=f)
        for order in itertools.permutations(range(8)):
            g,outs = bdd(8,expected,order)
            cost = len(g.nodes)
            hist[cost] += 1
            print("".join(map(str,order)),cost,sep=",",file=f)
            if best is None or cost<best[0]:
                best = cost,order
                g.write(path/"ordered.aag",outs)
                if verify(path/"ordered.aag",8,expected)["mismatches"]:
                    raise ValueError(best)
    result = dict(best=best,histogram=dict(sorted(hist.items())),seconds=time.perf_counter()-start)
    print(result)
    (path/"orders.json").write_text(json.dumps(result,indent=2))

if __name__=="__main__":
    import sys
    search(Path(sys.argv[1]))
