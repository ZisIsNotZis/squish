# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = ["z3-solver==4.15.4.0"]
# ///
"""Run ABC on the explicit arithmetic model. Use bounded exhaustive verification."""
import json,time,resource,tempfile
from pathlib import Path
from synthesis.abc_optimize import ABC_DEFAULT,run,aag_to_aig,aig_to_aag
from compare import LOCAL,SAT
from aig import verify


def experiment(n,source="structured"):
    root = Path(f"results/dyck{n}")
    tt = [int(x,16) for x in json.loads((root/"compiled.json").read_text())]
    with tempfile.TemporaryDirectory() as d:
        src = Path(d)/"src.aig"
        aag_to_aig(root/(source+".aag"),src)
        for mode,cmd in [("local",LOCAL),("sat",SAT)]:
            dst = Path(d)/"out.aig"
            dst.unlink(missing_ok=True)
            out = root/(("" if source=="structured" else source+"_")+mode+".aag")
            start = time.perf_counter()
            status,log = run(ABC_DEFAULT,f"read_aiger {src}; {cmd}; print_stats; write_aiger -s {dst}")
            out.with_suffix(".log").write_text(log.replace(d,"<tmp>"))
            if status or not dst.exists():
                raise ValueError(log)
            aig_to_aag(dst,out)
            check = verify(out,n-1,tt)
            record = dict(**check,total_s=time.perf_counter()-start,child_peak_KiB=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
            out.with_suffix(".json").write_text(json.dumps(record,indent=2))
            print(n,mode,record,flush=True)
            if check["mismatches"]:
                raise ValueError(record)

if __name__=="__main__":
    for n in (8,16):
        experiment(n)
        experiment(n,"raw")
