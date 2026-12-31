# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = ["z3-solver==4.15.4.0"]
# ///
"""Sift complete input orders. Check every shortlisted order against the original truth table."""
from aig import bdd,verify
from compare import abc,SAT
from pathlib import Path
import itertools,json,time,tempfile

def run(n):
    root = Path(f"results/dyck{n}")
    tt = [int(x,16) for x in json.loads((root/"compiled.json").read_text())]
    start = time.perf_counter()
    memo = {}
    def evaluate(order):
        if order not in memo:
            g,outs = bdd(n-1,tt,order)
            memo[order] = len(g.nodes)
        return memo[order]
    best = tuple(reversed(range(n-1)))
    if n==8:
        best = min(itertools.permutations(best),key=evaluate)
    else:
        for _ in range(3):
            initial = best
            for var in initial:
                rest = tuple(x for x in best if x!=var)
                choices = [rest[:j]+(var,)+rest[j:] for j in range(n-1)]
                best = min([best,*choices],key=evaluate)
            if best==initial:
                break
    with (root/"sift.csv").open("w") as f:
        for order,cost in memo.items():
            print(" ".join(map(str,order)),cost,sep=",",file=f)
    trials = []
    for i,order in enumerate(sorted(memo,key=evaluate)[:8]):
        g,outs = bdd(n-1,tt,order)
        src = root/f"sift{i}.aag"
        dst = root/f"sift{i}_sat.aag"
        g.write(src,outs)
        if verify(src,n-1,tt)["mismatches"]:
            raise ValueError(order)
        abc(src,dst,SAT)
        check = verify(dst,n-1,tt)
        if check["mismatches"]:
            raise ValueError(order)
        trials.append(dict(index=i,order=order,raw=evaluate(order),**check))
    record = dict(trials=trials,evaluated=len(memo),seconds=time.perf_counter()-start)
    print(n,len(memo),min(trials,key=lambda x:x["ands"]),flush=True)
    (root/"sift.json").write_text(json.dumps(record,indent=2))

if __name__=="__main__":
    for n in (8,16):
        run(n)
