# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = ["z3-solver==4.15.4.0"]
# ///
"""Compare ABC local vs SAT-enabled passes and 3-input resynthesis."""
from pathlib import Path
import json, tempfile, time, resource
from synthesis.abc_optimize import aag_to_aig,aig_to_aag,run,ABC_DEFAULT
from aig import read,verify
from symbolic import spec,prove,z
from exact import process

LOCAL = "strash; rewrite; refactor; balance; rewrite; refactor; balance; resub; rewrite; balance"
SAT = LOCAL+"; dch; ifraig"


def abc(src,dst,commands):
    with tempfile.TemporaryDirectory() as d:
        a,b = Path(d)/"in.aig",Path(d)/"out.aig"
        aag_to_aig(src,a)
        code,log = run(ABC_DEFAULT,f"read_aiger {a}; {commands}; print_stats; write_aiger -s {b}")
        if code or not b.exists():
            raise ValueError(log)
        aig_to_aag(b,dst)
        code,check = run(ABC_DEFAULT,f"cec {a} {b}")
        dst.with_suffix(".log").write_text((log+check).replace(d,"<tmp>"))
        if code or "Networks are equivalent" not in check:
            raise ValueError(check)


def compare(root):
    n = len(read(root/"raw.aag")[0].inputs)
    if n<=16:
        expected = [int(x,16) for x in json.loads((root/"oracle.json").read_text())]
    else:
        xs = z.Bools(" ".join(f"x{i}" for i in range(n)))
        expected = spec(xs,2)
    stages = [("raw","abc",LOCAL),("raw","sat",SAT),("abc","abc_exact",None),("sat","sat_exact",None)]
    for mode in ("compact","ordered","llm","bdd","threshold"):
        if (root/(mode+".aag")).exists():
            stages.append((mode,mode+"_sat",SAT))
    results = {}
    for name,mode,commands in stages:
        src,dst = root/(name+".aag"),root/(mode+".aag")
        start = time.perf_counter()
        if commands:
            abc(src,dst,commands)
        else:
            process(src,dst,dst.with_suffix(".cuts.json"))
        seconds = time.perf_counter()-start
        check = verify(dst,n,expected) if n<=16 else prove(dst,xs,expected)
        if check.get("mismatches",0) or check.get("status","unsat")!="unsat":
            raise ValueError(check)
        results[mode] = dict(source=name,seconds_including_cec=seconds,
            child_peak_KiB=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,**check)
        print(root.name,mode,check["ands"],check["depth"],flush=True)
        (root/"compare.json").write_text(json.dumps(results,indent=2))


if __name__=="__main__":
    import sys
    for name in sys.argv[1:]:
        compare(Path("results")/name)
