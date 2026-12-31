# /// script
# dependencies = ["z3-solver==4.15.4.0"]
# ///
"""Decision trees over real Transformer features, evaluated including feature cost."""
from pathlib import Path
from aig import read,verify,sweep,tables
from compare import abc,SAT
from dyck_opt import simulate
from resub.run import oracle
from functools import lru_cache
import time,json,resource
root=Path("results/internal")
ref=oracle(15)
tt=simulate("results/dyck16/observable.aag")
mask,inputs=tables(15)
keys=json.loads((root/"all_bits.json").read_text())
src=root/"all_bdd_sat.aag"
values=simulate(src)
report={}
support=json.loads((root/"support.json").read_text())
def run(domain,kind):
    start=time.monotonic()
    g,signals=read(src)
    outputs=[]
    previous=dict(zip(inputs,g.inputs))
    size=[]
    for pos in range(1,16):
        cols={v:s for v,s,key in zip(values,signals,keys) if key[1]==pos or (domain=="past" and key[1]<pos)}
        if domain in ("minimum","joint"):
            allowed=support[pos-1]["selected"] if domain=="minimum" else json.loads((root/"joint.json").read_text())["selected"]
            cols={v:s for v,s,key in zip(values,signals,keys) if key[1]==pos and key[0] in allowed}
            if "tokens" in allowed: cols[inputs[pos-1]]=g.inputs[pos-1]
        else: cols.update(previous)
        for vv in (tt[2*pos-2],tt[2*pos-1]^(tt[2*pos-2] if kind=="pv" else 0)):
            before=len(g.nodes)
            @lru_cache(None)
            def tree(on,off):
                if not on: return 0
                if not off: return 1
                a,b=on.bit_count(),off.bit_count()
                winner=None
                for x,s in cols.items():
                    y,z=x&on,x&off
                    c,d=y.bit_count(),z.bit_count()
                    if c+d in (0,a+b): continue
                    if (c==a and not d) or (d==b and not c):
                        return s^int(not c)
                    score=((c*b-d*a)**2/((c+d)*(a+b-c-d)), -s)
                    if winner is None or score>winner[0]:
                        winner=(score,s,y,z)
                _,s,y,z=winner
                return g.mux(s,tree(y,z),tree(on^y,off^z))
            wire=tree(vv,mask^vv)
            cols[vv]=wire
            previous[vv]=wire
            if kind=="pv" and len(outputs)%2: wire=g.xor(wire,outputs[-1])
            outputs.append(wire)
            size.append(len(g.nodes)-before)
    g,outputs=sweep(g,outputs)
    name=domain+"_"+kind
    a=root/(name+".aag"); b=root/(name+"_sat.aag")
    g.write(a,outputs)
    abc(a,b,SAT)
    checks=[verify(p,15,ref) for p in (a,b)]
    if any(c['mismatches'] for c in checks): raise ValueError(name)
    report[name]=dict(checks=checks,created=size,seconds=time.monotonic()-start,peak_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (root/"trees.json").write_text(json.dumps(report,indent=2))
    print(name,[c["ands"] for c in checks],flush=True)
for domain in ("local","past","minimum","joint"):
    for kind in ("pt","pv"): run(domain,kind)
