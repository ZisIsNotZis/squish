# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["dd==0.6.0"]
# ///
"""Per-output-pair choice of label basis and exact residuals. No sample labels."""
from pathlib import Path
from dd import cudd
from symbolic_share import evaluate,lower,machine
from aig import Graph,read,sweep
from functools import lru_cache
import json,time,resource


def emit(n):
    start=time.perf_counter()
    root=Path(f"results/dyck{n}")
    folder=root/"symbolic"
    folder.mkdir(exist_ok=True)
    mgr=cudd.BDD()
    mgr.configure(reordering=False,max_memory=1<<30)
    mgr.declare(*(f"x{i}" for i in reversed(range(n-1))))
    model=evaluate(mgr,*read(Path(f"results/sparse_readout/n{n}.aag")))
    ctl=Graph(n-1)
    ideal=evaluate(mgr,ctl,machine(ctl))
    xor=lambda a,b:mgr.apply("xor",a,b)
    def triple(v):
        return [v[0],v[1],xor(*v)]
    g=Graph(n-1)
    reference=machine(g)
    pairs=[(0,1),(0,2),(1,2)]
    choices=[]
    for i in range(0,len(model),2):
        values=triple(model[i:i+2])
        offset=triple(ideal[i:i+2])
        residual=[xor(x,y) for x,y in zip(values,offset)]
        bits=lower(g,values+residual)
        rp,rt=reference[i:i+2]
        base=[rp,rt,g.xor(rp,rt)]
        variants=[]
        for a,b in pairs:
            for flags in range(4):
                encoded=[g.xor(bits[3+j],base[j]) if flags>>k&1 else bits[j] for k,j in enumerate((a,b))]
                decoded={a:encoded[0],b:encoded[1]}
                decoded[3-a-b]=g.xor(*encoded)
                variants.append((decoded[0],decoded[1]))
        choices.append(variants)
    def circuit(order):
        return sweep(g,[x for i,k in enumerate(order) for x in choices[i][k]])
    @lru_cache(None)
    def score(order):
        return len(circuit(order)[0].nodes)
    winners={}
    for init in (0,3,4,7,8,11):
        order=(init,)*(n-1)
        while True:
            old=order
            for j in reversed(range(n-1)):
                variants=[order[:j]+(k,)+order[j+1:] for k in range(12)]
                order=min([order,*variants],key=score)
            if old==order:
                break
        winners[order]=score(order)
    result=[]
    for i,order in enumerate(sorted(winners,key=score)):
        h,outs=circuit(order)
        path=folder/f"mixed{i}.aag"
        h.write(path,outs)
        if evaluate(mgr,*read(path))!=model:
            raise ValueError(order)
        result.append(dict(name=path.stem,ands=score(order),selection=order))
    report=dict(seconds=time.perf_counter()-start,process_peak_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                considered=score.cache_info().misses,choices=result)
    print(n,report,flush=True)
    (folder/"mixed.json").write_text(json.dumps(report,indent=2))

if __name__=="__main__":
    emit(16)
