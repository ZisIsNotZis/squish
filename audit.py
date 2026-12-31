# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["dd==0.6.0"]
# ///
"""Check every retained trial on labels and compare both selected nets symbolically."""
from collections import Counter
from pathlib import Path
import json
from symbolic_share import cudd,evaluate
from aig import read,verify
from resub.run import oracle

report={}
for n,key in [(7,"prefix"),(15,"observable"),(15,"unordered")]:
    tt=oracle(n)
    stats=Counter()
    for work in ("multi","residual","exact8","resub"):
        for path in sorted(Path(work).rglob("*.aag")):
            if int(path.open().readline().split()[2])!=n:
                continue
            check=verify(path,n,tt)
            if check["mismatches"]:
                raise ValueError(path,check)
            stats[work]+=1
    root=Path(f"results/dyck{n+1}")
    manager=cudd.BDD()
    manager.declare(*(f"x{i}" for i in range(n)))
    left=evaluate(manager,*read(root/"structured.aag"))
    right=evaluate(manager,*read(root/(key+".aag")))
    if left!=right or len(left)!=2*n:
        raise ValueError(key)
    report[key]=dict(inputs=1<<n,checked_trials=dict(stats),equal_symbolic_outputs=len(left))
    del left,right,manager
print(report)
Path("results/audit.json").write_text(json.dumps(report,indent=2))
