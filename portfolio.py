# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = ["z3-solver==4.15.4.0"]
# ///
"""Take best proven AIG at each round; stop at a fixed point or a finite descent bound."""
from pathlib import Path
import json,time
from compare import abc
from aig import verify
from exact import process

PASSES = {
    "dc":"dc2; dc2; balance; rewrite -z; refactor -z; balance; dc2",
    "resub":"resub -K 8 -N 2; balance; resub -K 12 -N 2; rewrite -z; refactor; balance",
    "gia":"&get; &syn2; &put",
    "compress":"&get; &compress3rs; &put",
    "cut":None,
}

def optimize(n,source,start_round=0):
    root = Path(f"results/dyck{n}")
    tt = [int(x,16) for x in json.loads((root/"compiled.json").read_text())]
    src = root/(source+".aag")
    results = json.loads((root/"portfolio.json").read_text()) if start_round else []
    for i in range(start_round,100):
        init = verify(src,n-1,tt)
        best = (init["ands"],init["depth"])
        winner = src
        for name,commands in PASSES.items():
            dst = root/f"round{i}_{name}.aag"
            start = time.perf_counter()
            if commands:
                abc(src,dst,commands)
            else:
                process(src,dst,dst.with_suffix(".cuts.json"))
            check = verify(dst,n-1,tt)
            if check["mismatches"]:
                raise ValueError(check)
            score = check["ands"],check["depth"]
            if score<best:
                best,winner = score,dst
            results.append(dict(source=src.stem,target=dst.stem,seconds=time.perf_counter()-start,**check))
            print(n,i,name,score,flush=True)
            (root/"portfolio.json").write_text(json.dumps(results,indent=2))
        if winner==src:
            break
        src = winner

if __name__=="__main__":
    optimize(8,"sift7_sat")
    optimize(16,"control_PV10_sat")
