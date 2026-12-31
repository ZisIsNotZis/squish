# /// script
# dependencies = ["z3-solver==4.15.4.0"]
# ///
"""Minimum categorical feature support on the reachable domain, via conflict pairs."""
from pathlib import Path
import json,time,z3
from dyck_opt import simulate
root=Path("results/internal")
labels=Path("models/dyck/oracle16.txt").read_text().splitlines()
cols=json.loads((root/"all_bits.json").read_text())
bits=simulate(root/"all_bdd_sat.aag")
report=[]
for pos in range(1,16):
    start=time.monotonic()
    names=["tokens"]+sorted({k for k,i,v in cols})
    patterns=[1<<0 if x>>(pos-1)&1 else 0 for x in range(1<<pos)]
    # Use a separate 37-bit block per nonzero category code bit.
    ids={k:{} for k in names}
    for (k,i,c),t in zip(cols,bits):
        if i!=pos: continue
        code=ids[k].setdefault(c,len(ids[k]))
        if not code: continue
        packed=sum(1<<(names.index(k)+37*j) for j in range(code.bit_length()) if code>>j&1)
        raw=t.to_bytes(4096,"little")
        for x in range(1<<pos):
            if raw[x//8]>>(x%8)&1: patterns[x]|=packed
    target=[s[pos-1] for s in labels[:1<<pos]]
    vars=z3.Bools(" ".join("v"+str(i) for i in range(37)))
    solver=z3.Solver()
    conflicts={}
    count=0
    while True:
        bound=z3.AtMost(*vars,count)
        if solver.check(bound)!=z3.sat:
            if solver.check(bound)!=z3.unsat: raise ValueError("unknown")
            count+=1
            if count>37: raise ValueError(pos)
            continue
        m=solver.model()
        subset=[i for i,v in enumerate(vars) if z3.is_true(m[v])]
        mask=sum(1<<(i+37*j) for i in subset for j in range(8))
        seen={}
        extra={}
        for x,p in enumerate(patterns):
            y=seen.setdefault(p&mask,x)
            if target[x]==target[y]: continue
            diff=p^patterns[y]
            d=0
            while diff:
                d|=diff&((1<<37)-1)
                diff>>=37
            if not d: raise ValueError((x,y))
            extra[d]=(x,y)
        if not extra: break
        for d in sorted(extra,key=int.bit_count)[:64]:
            conflicts[d]=extra[d]
            solver.add(z3.Or(*[v for i,v in enumerate(vars) if d>>i&1]))
    result=dict(pos=pos,minimum=count,selected=[names[i] for i in subset],patterns=len(set(patterns)),witnesses=list(conflicts.values()),seconds=time.monotonic()-start)
    report.append(result)
    print(pos,count,len(conflicts),result["patterns"],flush=True)
    (root/"support.json").write_text(json.dumps(report,indent=2))
