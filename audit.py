# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["dd==0.6.0"]
# ///
"""Replay retained trials on labels and compare selected nets symbolically."""
from collections import Counter
from pathlib import Path
import json
from symbolic_share import cudd,evaluate
from aig import read,verify
from resub.run import oracle

report={}
for n,keys in [(7,['prefix']),(15,['observable','unordered','paired','refined','shallow','regroup','edges','edges_short','partial','partial_mid','partial_short'])]:
    if n==15:
        keys+=['balanced','balanced_short']
        keys.extend(row['name'] for row in json.loads(Path('results/depth/frontier.json').read_text()))
    tt=oracle(n)
    stats=Counter()
    for work in ("multi","residual","exact8","resub","results/windows","results/regroup","results/edges","results/partial","results/depth"):
        for path in sorted(Path(work).rglob("*.aag")):
            with path.open() as f:
                if int(f.readline().split()[2])!=n:
                    continue
            check=verify(path,n,tt)
            if check["mismatches"]:
                raise ValueError(path,check)
            stats[work]+=1
    root=Path(f"results/dyck{n+1}")
    manager=cudd.BDD()
    manager.declare(*(f"x{i}" for i in range(n)))
    left=evaluate(manager,*read(root/"structured.aag"))
    for key in keys:
        right=evaluate(manager,*read(root/(key+".aag")))
        if left!=right or len(left)!=2*n:
            raise ValueError(key)
        report[key]=dict(inputs=1<<n,checked_trials=dict(stats),equal_symbolic_outputs=len(left))
        del right
    del left,manager
print(report)
Path("results/audit.json").write_text(json.dumps(report,indent=2))
