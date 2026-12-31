# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["dd==0.6.0","z3-solver==4.15.4.0"]
# ///
"""Select circuits only via symbolic root equality and gate counts."""
from pathlib import Path
from dd import cudd
from symbolic_share import evaluate
from aig import read
from compare import abc,SAT
from portfolio import PASSES
from exact import process
import json,time,hashlib


def run(n):
    root=Path(f"results/dyck{n}")
    folder=root/"symbolic"
    start=time.perf_counter()
    mgr=cudd.BDD()
    mgr.configure(reordering=False,max_memory=1<<30)
    mgr.declare(*(f"x{i}" for i in reversed(range(n-1))))
    expected=evaluate(mgr,*read(root/"structured.aag"))
    records=[]
    def check(path):
        g,outs=read(path)
        if evaluate(mgr,g,outs)!=expected:
            raise ValueError(path)
        depth=[0]*n
        for a,b in g.nodes:
            depth.append(1+max(depth[a//2],depth[b//2]))
        score=len(g.nodes),max(depth[x//2] for x in outs)
        records.append(dict(path=str(path),ands=score[0],depth=score[1],equivalent=True,
                            sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        return score
    check(Path(f"results/sparse_readout/n{n}.aag"))
    candidates=[]
    seen={}
    for name in ["direct","corrected"]+[p.stem for p in sorted(folder.glob("mixed?.aag"))]:
        src=folder/(name+".aag")
        check(src)
        digest=records[-1]["sha256"]
        if digest in seen:
            continue
        seen[digest]=name
        dst=folder/(name+"_sat.aag")
        abc(src,dst,SAT)
        candidates.append((check(dst),dst))
    print(n,[(p.name,s) for s,p in candidates],flush=True)
    best,src=min(candidates)
    for i in range(50):
        winner=src
        for name,cmd in PASSES.items():
            dst=folder/f"p{i}_{name}.aag"
            if cmd:
                abc(src,dst,cmd)
            else:
                process(src,dst,dst.with_suffix(".cuts.json"))
            score=check(dst)
            records[-1]["source"]=src.name
            if score<best:
                best,winner=score,dst
        if src==winner:
            break
        src=winner
        print(n,i,best,flush=True)
    previous=root/("round15_compress.aag" if n==16 else "round0_compress.aag")
    if previous.is_file():
        check(previous)
    data=dict(best=str(src),score=best,seconds=time.perf_counter()-start,checks=records)
    (folder/"equivalence.json").write_text(json.dumps(data,indent=2))
    print("best",src,best,flush=True)

if __name__=="__main__":
    run(8)
    run(16)
