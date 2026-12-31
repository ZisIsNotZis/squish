# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = ["z3-solver==4.15.4.0"]
# ///
"""Independent symbolic spec, including leftmost tie even on zero matches."""
import json
import time
import resource
import sys
from pathlib import Path
import z3 as z
import tiny
from aig import Graph,read,sweep


def spec(xs,layers):
    h = [(x,z.BoolVal(bool(i%2))) for i,x in enumerate(xs)]
    for layer in range(layers):
        state = []
        for a,b in h:
            q = z.Not(a) if layer%2 else a
            # Compare against the running best score, retaining the earliest tie.
            best = h[0][1]==q
            v = z.Xor(*h[0])
            for x,k in h[1:]:
                score = k==q
                v = z.If(z.And(score,z.Not(best)),z.Xor(x,k),v)
                best = z.Or(best,score)
            p,r = z.Xor(a,v),z.Xor(b,v)
            u,w = z.Xor(p,r),z.Or(p,r)
            l,t = z.And(u,z.Not(w)),z.And(w,z.Not(u))
            state.append((z.Xor(u,t),z.Xor(z.Xor(w,l),t)))
        h = state
    return [x for x,k in h]


def compact(g,layers):
    """Only two possible queries. Compute each winning value once per block."""
    h = [(x,i%2) for i,x in enumerate(g.inputs)]
    for layer in range(layers):
        vals = []
        for q in (0,1):
            v = g.xor(*h[0])
            for x,k in reversed(h):
                v = g.mux(k^(q^1),g.xor(x,k),v)
            vals.append(v)
        state = []
        for a,b in h:
            v = g.mux(a^(layer%2),vals[1],vals[0])
            # FFN and normalization collapsed by the two-bit truth table.
            state.append((g.or_(g.xor(a,v),g.xor(b,v)),g.xor(a,b)))
        h = state
    return [x for x,k in h]


def prove(path,xs,expected):
    g,outs = read(path)
    if len(xs)!=len(g.inputs) or len(outs)!=len(expected):
        raise ValueError("Interface changed")
    vals = [z.BoolVal(False),*xs]
    depths = [0]*len(vals)
    def val(lit):
        y = vals[lit//2]
        return z.Not(y) if lit&1 else y
    for a,b in g.nodes:
        vals.append(z.And(val(a),val(b)))
        depths.append(max(depths[a//2],depths[b//2])+1)
    solver = z.Solver()
    solver.set(timeout=120000)
    solver.add(z.Or([val(x)!=want for x,want in zip(outs,expected)]))
    path.with_suffix(".smt2").write_text(solver.to_smt2())
    start = time.perf_counter()
    status = solver.check()
    witness = [int(z.is_true(solver.model().eval(x,model_completion=True))) for x in xs] if status==z.sat else None
    return dict(status=str(status),ands=len(g.nodes),depth=max(depths[x//2] for x in outs),
                solve_s=time.perf_counter()-start,peak_process_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                witness=witness,statistics=dict(list(solver.statistics())))


if __name__=="__main__":
    n,layers = map(int,sys.argv[1:3])
    root = Path(f"results/tiny{n}x{layers}")
    root.mkdir(exist_ok=True,parents=True)
    xs = z.Bools(" ".join(f"x{i}" for i in range(n)))
    expected = spec(xs,layers)
    report = dict(z3=z.get_version_string(),python=sys.version,stages={})
    for mode in ["raw","strash","compact","broken"]:
        path = root/(mode+".aag")
        g = Graph(n,mode!="raw")
        outs = compact(g,layers) if mode in ("compact","broken") else tiny.compile_model(g,g.inputs,layers)
        if mode=="broken":
            cube = 1
            for x in g.inputs:
                cube = g.and_(cube,x)
            outs[0] = g.xor(outs[0],cube)
        g,outs = sweep(g,outs)
        g.write(path,outs)
        check = prove(path,xs,expected)
        report["stages"][mode] = check
        print(mode,check["status"],check["ands"],check["depth"],check["witness"],flush=True)
        (root/"sat.json").write_text(json.dumps(report,indent=2))
        if check["status"]!=("sat" if mode=="broken" else "unsat"):
            raise ValueError(check)
