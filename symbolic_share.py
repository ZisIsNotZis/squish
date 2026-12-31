# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["dd==0.6.0"]
# ///
"""Compose the trained model as Boolean functions. No examples or tables as inputs."""
from pathlib import Path
from collections import Counter
from functools import lru_cache
import hashlib,json,time,resource,sys
from dd import cudd
from aig import Graph,read,sweep


def evaluate(manager,g,outs):
    remaining=Counter(t//2 for pair in g.nodes for t in pair)
    remaining.update(t//2 for t in outs)
    wires=[manager.false]+[manager.var(f"x{i}") for i in range(len(g.inputs))]
    def lit(x):
        return ~wires[x//2] if x&1 else wires[x//2]
    for a,b in g.nodes:
        wires.append(lit(a)&lit(b))
        for i in (a//2,b//2):
            remaining[i]-=1
            if remaining[i]==0:
                wires[i]=None
    return [lit(x) for x in outs]


def lower(g,functions):
    @lru_cache(None)
    def first(v):
        if v.negated:
            return not first(~v)
        return True if v.var is None else first(v.low)
    @lru_cache(None)
    def rec(v):
        if v.var is None:
            return int(not v.negated)
        if first(v):
            return rec(~v)^1
        lo=rec(~v.low if v.negated else v.low)
        hi=rec(~v.high if v.negated else v.high)
        return g.mux(g.inputs[int(v.var[1:])],hi,lo)
    result=[rec(f) for f in functions]
    first.cache_clear()
    rec.cache_clear()
    return result


def machine(g):
    state=[1]
    out=[]
    for x in g.inputs:
        state=[g.mux(x,state[j+1] if j+1<len(state) else 0,state[j-1] if j else 0)
               for j in range(len(state)+1)]
        active=0
        for p in state[1:]:
            active=g.or_(active,p)
        out.extend([active,state[0]])
    return out


def run(n):
    root=Path(f"results/dyck{n}")
    outdir=root/"symbolic"
    outdir.mkdir(exist_ok=True)
    start=time.perf_counter()
    mgr=cudd.BDD()
    mgr.configure(reordering=False,max_memory=1<<30)
    mgr.declare(*(f"x{i}" for i in reversed(range(n-1))))
    src=root/"structured.aag"
    model=evaluate(mgr,*read(src))
    report=dict(model_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
                python=sys.version,cudd=cudd.__version__,compose_s=time.perf_counter()-start)
    control=Graph(n-1)
    ideal=evaluate(mgr,control,machine(control))
    for mode in ("direct","corrected"):
        g=Graph(n-1)
        if mode=="direct":
            outputs=lower(g,model)
        else:
            diff=[mgr.apply("xor",a,b) for a,b in zip(model,ideal)]
            pv=[]
            for a,b in zip(diff[::2],diff[1::2]):
                pv.extend([a,mgr.apply("xor",a,b)])
            encoded=lower(g,pv)
            pt=[]
            for a,b in zip(encoded[::2],encoded[1::2]):
                pt.extend([a,g.xor(a,b)])
            outputs=[g.xor(a,b) for a,b in zip(pt,machine(g))]
        g,outputs=sweep(g,outputs)
        dst=outdir/(mode+".aag")
        g.write(dst,outputs)
        if evaluate(mgr,*read(dst))!=model:
            raise ValueError(mode)
        report[mode]=dict(ands=len(g.nodes),sha256=hashlib.sha256(dst.read_bytes()).hexdigest(),
                          all_output_roots_equal=True)
    report.update(cpu_process_peak_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  total_s=time.perf_counter()-start,stats=mgr.statistics())
    (outdir/"compose.json").write_text(json.dumps(report,indent=2))
    print(n,report,flush=True)

if __name__=="__main__":
    for n in (8,16):
        run(n)
