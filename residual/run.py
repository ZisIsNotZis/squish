"""Rebuild, ABC/SAT optimize, then independently certify both candidates."""
import json, resource, time
from pathlib import Path
from sparse_cover import build, build_pattern_partition, certify
from compare import abc, SAT

OUT = Path(__file__).resolve().parent

def main():
    build(); build_pattern_partition()
    expected=certify()
    rows={}
    for name in ("sparse_cover","pattern_partition"):
        src=OUT/(name+".aag"); dst=OUT/(name+"_sat.aag")
        start=time.perf_counter(); abc(src,dst,SAT); elapsed=time.perf_counter()-start
        rows[name+"_sat"]={**expected["candidates"][dst.stem],
            "abc_sat_seconds_including_cec":elapsed,
            "child_peak_KiB":resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
            "abc_log":name+"_sat.log"}
    result={"oracle_sha256":expected["oracle_sha256"],"assignments":expected["assignments"],
        "candidates":expected["candidates"],"abc_sat_runs":rows}
    (OUT/"certification.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))

if __name__=="__main__": main()
