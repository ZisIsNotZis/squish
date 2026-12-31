# /// script
# dependencies = ["z3-solver==4.15.4.0"]
# ///
"""Cost of preserving categorical observables vs preserving only the final labels."""
from dyck import features,load
from aig import Graph,verify,bdd,sweep,tables
from dyck_opt import simulate
from compare import abc,SAT
import json,time,resource
from pathlib import Path
root=Path("results/internal")
root.mkdir(exist_ok=True)
g=Graph(15)
h=features(g,*load()[:2])
report={}
for name in ["attn","mlp","all"]:
    start=time.monotonic()
    group=[(k,i,str(c),v) for k,cols in h.items() if k.endswith("_outputs") and (name=="all" or k.startswith(name)) for i,row in enumerate(cols) for c,v in row.items()]
    net,o=sweep(g,[r[-1] for r in group])
    src=root/f"{name}_raw.aag"
    net.write(src,o)
    ref=simulate(src)
    (root/f"{name}_bits.json").write_text(json.dumps([x[:3] for x in group]))
    b,y=bdd(15,ref,list(reversed(range(15))))
    dst=root/f"{name}_bdd.aag"
    b.write(dst,y)
    checks={}
    for p in (src,dst):
        opt=p.with_name(p.stem+"_sat.aag")
        abc(p,opt,SAT)
        for path in (p,opt):
            checks[path.name]=verify(path,15,ref)
            if checks[path.name]["mismatches"]: raise ValueError(path)
    report[name]=dict(outputs=len(ref),checks=checks,seconds=time.monotonic()-start,peak_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    print(name,len(ref),[a["ands"] for a in checks.values()],flush=True)
    (root/"cost.json").write_text(json.dumps(report,indent=2))
