# /// script
# dependencies = ["z3-solver==4.15.4.0"]
# ///
"""Exact state factorization across all prefix/suffix cuts of the label map."""
from pathlib import Path
from collections import Counter
from functools import reduce
import json,time,resource
from aig import Graph,verify,sweep
from compare import abc,SAT
from exceptions import machine
from dyck_opt import simulate
from resub.run import oracle

root=Path("results/states")
root.mkdir(exist_ok=True)
ref=oracle(15)
tt=simulate("results/dyck16/observable.aag")
ideal=simulate("results/dyck16/ideal.control")
report={}
def run(mode,linear):
    start=time.monotonic()
    g=Graph(15)
    outputs=[]
    ranks=[]
    def rec(rows,n):
        mask=(1<<(1<<n))-1
        if n==0:
            return rows
        piv={}; basis=[mask]; encoding={0:0,mask:1}
        for t,freq in Counter(rows).most_common():
            if t in encoding: continue
            y=t; code=0
            if y&1:
                y^=mask; code=1
            while y and y.bit_length() in piv:
                v,c=piv[y.bit_length()]
                y^=v; code^=c
            if not y:
                encoding[t]=code
            else:
                b=1<<len(basis)
                piv[y.bit_length()]=(y,code^b)
                basis.append(t)
                encoding[t]=b
            encoding[t^mask]=encoding[t]^1
        ranks.append([n,len(set(min(t,mask^t) for t in rows)),len(basis)-1])
        if not linear:
            basis=[mask]+sorted({min(t,t^mask) for t in rows}-{0})
            encoding={0:0,mask:1}
            for i,t in enumerate(basis[1:],1):
                encoding[t]=1<<i; encoding[t^mask]=(1<<i)^1
        size=1<<(n-1)
        children=rec([v for t in basis[1:] for v in (t&((1<<size)-1),t>>size)],n-1)
        wires=[1]+[g.mux(g.inputs[n-1],b,a) for a,b in zip(children[::2],children[1::2])]
        def decode(c):
            return reduce(g.xor,(w for i,w in enumerate(wires) if c>>i&1),0)
        return [decode(encoding[t]) for t in rows]
    def transform(xs):
        return [x^(xs[i-1] if i%2 and mode.endswith('pv') else 0) for i,x in enumerate(xs)]
    rows=[t^(ideal[i] if mode.startswith("delta") else 0) for i,t in enumerate(tt)]
    outputs=rec(transform(rows),15)
    if mode.endswith('pv'):
        outputs=[g.xor(t,outputs[i-1]) if i%2 else t for i,t in enumerate(outputs)]
    if mode.startswith("delta"):
        outputs=[g.xor(a,b) for a,b in zip(outputs,machine(g))]
    g,outputs=sweep(g,outputs)
    name=mode+("_rank" if linear else "_distinct")
    src=root/(name+".aag"); dst=root/(name+"_sat.aag")
    g.write(src,outputs)
    abc(src,dst,SAT)
    checks=[verify(p,15,ref) for p in (src,dst)]
    if any(c["mismatches"] for c in checks): raise ValueError(name)
    report[name]=dict(profile=ranks,checks=checks,seconds=time.monotonic()-start,peak_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    print(name,[c["ands"] for c in checks],max(r[2] for r in ranks),flush=True)
    (root/"report.json").write_text(json.dumps(report,indent=2))
if __name__=="__main__":
    for mode in ("plain","plainpv","delta","deltapv"):
        for linear in (False,True): run(mode,linear)
