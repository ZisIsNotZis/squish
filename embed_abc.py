"""ABC on the real decoder, validated by exhaustive all-output comparison."""
import json,hashlib,resource,time,tempfile
from pathlib import Path
from embedding import ROOT,load
from aig import verify
from synthesis.abc_optimize import aag_to_aig,aig_to_aag,run,ABC_DEFAULT

if __name__=="__main__":
    weights,expected = load()
    for mode in ("decoder9","reverse"):
        src = ROOT/(mode+".aag")
        dst = ROOT/(mode+"_abc.aag")
        with tempfile.TemporaryDirectory() as d:
            a,b = Path(d)/"in.aig",Path(d)/"out.aig"
            aag_to_aig(src,a)
            cmd = f"read_aiger {a}; strash; rewrite; refactor; balance; rewrite; refactor; balance; resub; rewrite; balance; print_stats; write_aiger -s {b}"
            start = time.perf_counter()
            code,log = run(ABC_DEFAULT,cmd)
            duration = time.perf_counter()-start
            dst.with_suffix(".log").write_text(log.replace(d,"<tmp>"))
            if code or not b.exists():
                raise ValueError(log)
            aig_to_aag(b,dst)
        check = verify(dst,9,expected)
        result = dict(**check,abc_s=duration,peak_child_KiB=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                      aag_sha256=hashlib.sha256(dst.read_bytes()).hexdigest())
        dst.with_suffix(".json").write_text(json.dumps(result,indent=2))
        print(mode,result,flush=True)
        if check["mismatches"]:
            raise ValueError(check)
