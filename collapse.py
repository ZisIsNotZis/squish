# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = ["z3-solver==4.15.4.0"]
# ///
"""Two-block closed form, valid only for the frozen tiny benchmark."""
from symbolic import spec,prove,z
from aig import Graph,sweep,verify
from compare import abc,SAT
from pathlib import Path
import json


def collapse(g,priority=False):
    x = g.inputs
    # b_i = x_i XOR parity(i). First block returns (b_i OR x_parity, b_i).
    # The second block takes x_parity for its first key-0 winner. No match gives 0.
    s = 0
    if priority:
        # Reaching position 2 implies x0=1 and x1=0. Now even wins return 1.
        for i in reversed(range(2,len(x))):
            s = g.and_(x[i]^1,s) if i%2 else g.or_(x[i]^1,s)
        s = g.and_(x[0],g.or_(x[1],s))
    else:
        for i in reversed(range(len(x))):
            s = g.mux(x[i]^(i%2),s,x[i%2])
    return [g.mux(bit^(i%2),s^1,x[i%2]) for i,bit in enumerate(x)]


if __name__=="__main__":
    for priority in (False,True):
      name = "priority" if priority else "collapsed"
      for n in [8,16,32]:
        root = Path(f"results/tiny{n}x2")
        g = Graph(n)
        g,outs = sweep(g,collapse(g,priority))
        src = root/(name+".aag")
        g.write(src,outs)
        dst = root/(name+"_sat.aag")
        abc(src,dst,SAT)
        xs = z.Bools(" ".join(f"x{i}" for i in range(n)))
        expected = spec(xs,2)
        stats = {}
        for f in [src,dst]:
            check = prove(f,xs,expected)
            print(n,f.stem,check["status"],check["ands"],check["depth"])
            if check["status"]!="unsat":
                raise ValueError(check)
            if n<=16:
                tt = [int(x,16) for x in json.loads((root/"oracle.json").read_text())]
                if verify(f,n,tt)["mismatches"]:
                    raise ValueError(f)
            stats[f.stem] = check
        (root/("priority.json" if priority else "collapse.json")).write_text(json.dumps(stats,indent=2))
