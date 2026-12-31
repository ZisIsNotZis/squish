# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = ["z3-solver==4.15.4.0"]
# ///
"""Optimize the compiled model independently of the upstream label file."""
import json,time,resource
from pathlib import Path
from aig import read,verify,bdd,tables
from compare import abc,SAT,LOCAL
from exact import process


def simulate(src):
    g,outs = read(src)
    mask,inputs = tables(len(g.inputs))
    values = [0,*inputs]
    def val(x):
        return values[x//2]^(mask if x&1 else 0)
    for a,b in g.nodes:
        values.append(val(a)&val(b))
    return [val(x) for x in outs]


def run(n):
    root = Path(f"results/dyck{n}")
    source = root/"structured.aag"
    tt = simulate(source)
    (root/"compiled.json").write_text(json.dumps([hex(x) for x in tt]))
    results = {}
    for mode in ("natural","reverse","natural_abc","natural_sat","reverse_sat","natural_sat_exact","reverse_sat_exact"):
        dst = root/(mode+".aag")
        started = time.perf_counter()
        if mode.endswith("_exact"):
            process(root/(mode[:-6]+".aag"),dst,dst.with_suffix(".cuts.json"))
        elif "_" in mode:
            abc(root/(mode.split("_")[0]+".aag"),dst,LOCAL if mode.endswith("_abc") else SAT)
        else:
            g,outs = bdd(n-1,tt,list(range(n-1))[::1 if mode=="natural" else -1])
            g.write(dst,outs)
        check = verify(dst,n-1,tt)
        print(n,mode,check,flush=True)
        results[mode] = dict(**check,seconds=time.perf_counter()-started,
                             process_peak_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        (root/"internal.json").write_text(json.dumps(results,indent=2))
        if check["mismatches"]:
            raise ValueError(check)


if __name__=="__main__":
    for n in (8,16):
        run(n)
