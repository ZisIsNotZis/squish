# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = ["z3-solver==4.15.4.0"]
# ///
"""Exact residual corrections to an ideal causal bracket state machine."""
from pathlib import Path
from aig import Graph,bdd,sweep,verify
from compare import abc,SAT
from dyck_opt import simulate
import json

def machine(g):
    state = [1]
    outs = []
    for x in g.inputs:
        state = [g.mux(x,state[j+1] if j+1<len(state) else 0,state[j-1] if j else 0)
                 for j in range(len(state)+1)]
        active = 0
        for y in state[1:]:
            active = g.or_(active,y)
        outs.extend([active,state[0]])
    return outs

def run(n):
    root = Path(f"results/dyck{n}")
    tt = [int(x,16) for x in json.loads((root/"compiled.json").read_text())]
    control = root/"ideal.control"
    g = Graph(n-1)
    g.write(control,machine(g))
    delta = [a^b for a,b in zip(tt,simulate(control))]
    results = {}
    for name,order in [("forward",list(range(n-1))),("backward",list(reversed(range(n-1))))]:
        g,corrections = bdd(n-1,delta,order)
        fresh = machine(g)
        g,outs = sweep(g,[g.xor(a,b) for a,b in zip(fresh,corrections)])
        src = root/f"delta_{name}.aag"
        dst = root/f"delta_{name}_sat.aag"
        g.write(src,outs)
        abc(src,dst,SAT)
        for p in (src,dst):
            check = verify(p,n-1,tt)
            if check["mismatches"]:
                raise ValueError(check)
            results[p.stem] = check
            print(n,p.stem,check)
    results["uncorrected_ideal"] = verify(control,n-1,tt)
    (root/"delta.json").write_text(json.dumps(results,indent=2))

if __name__=="__main__":
    for n in (8,16):
        run(n)
