# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = ["z3-solver==4.15.4.0"]
# ///
"""Alternate global resubstitution and structurally different ABC passes."""
from pathlib import Path
import sys,json,time,random
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from aig import Graph,read,verify
from compare import abc
from portfolio import PASSES
from run import attempt,oracle

def reorder(src,dst,seed):
    g,outs=read(src)
    r=random.Random(seed)
    result=Graph(len(g.inputs))
    seen={i:i*2 for i in range(len(g.inputs)+1)}
    def copy(t):
        i=t//2
        if i not in seen:
            a,b=g.nodes[i-len(g.inputs)-1]
            if r.getrandbits(1):
                a,b=b,a
            seen[i]=result.and_(copy(a),copy(b))
        return seen[i]^(t&1)
    order=list(outs)
    r.shuffle(order)
    for x in order:
        copy(x)
    result.write(dst,[copy(x) for x in outs])


def run(src,folder,n=15):
    tt=oracle(n)
    best=verify(src,n,tt)
    folder.mkdir(exist_ok=True,parents=True)
    report=[]
    for i in range(16):
        start=time.perf_counter()
        trials=[]
        for name,cmd in PASSES.items():
            if name in ("gia","cut"):
                continue
            dst=folder/f"{i}_{name}.aag"
            abc(src,dst,cmd)
            check=verify(dst,n,tt)
            if check["mismatches"]:
                raise ValueError(check)
            trials.append((check["ands"],check["depth"],dst))
        score,depth,abc_winner=min(trials)
        ordered=folder/f"{i}_ordered.aag"
        reorder(abc_winner if score<=best["ands"] else src,ordered,i)
        dst=folder/f"{i}_resubst.aag"
        info=attempt(ordered,dst,1,tt)
        trials.append((info["ands"],info["depth"],dst))
        count,depth,winner=min(trials)
        report.append(dict(round=i,source=str(src),candidates=[(a,b,str(p)) for a,b,p in trials],seconds=time.perf_counter()-start,odc=info))
        (folder/"refine.json").write_text(json.dumps(report,indent=2))
        print(i,count,depth,winner,flush=True)
        if (count,depth)<(best["ands"],best["depth"]):
            src=winner
            best=verify(src,n,tt)
        elif i>=3 and len({r["source"] for r in report[-4:]})==1:
            break

if __name__=="__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]))
