"""Offline experiment reader. No server, remote script, or external data requests."""
import json
from pathlib import Path
from aig import read
from visualize import draw


def package(n):
    root = Path(f"results/dyck{n}")
    cert = json.loads((root/"certificate.json").read_text())
    best = root/(cert["best"]+".aag")
    draw(best)
    graph,outs = read(best)
    def hist(src):
        g,_ = read(src)
        ds = [0]*n
        for a,b in g.nodes:
            ds.append(1+max(ds[a//2],ds[b//2]))
        bins = [0]*max(ds)
        for d in ds[n:]:
            bins[d-1] += 1
        return bins
    stages = ["raw","fold","structured","raw_local","raw_sat","local","sat","reverse","reverse_sat"]
    if n==16:
        stages.extend(["delta_backward_sat","llm_sat","control_PV10_sat","round15_compress","observable"])
    else:
        stages.append("round0_compress")
    stages.append(cert["best"])
    comparison = None
    if cert["best"] == "unordered" and "observable" in cert["stages"]:
        comparison = [
            ["observable", cert["stages"]["observable"]["ands"], cert["stages"]["observable"]["depth"]],
            [cert["best"], cert["stages"][cert["best"]]["ands"], cert["stages"][cert["best"]]["depth"]],
        ]
    return dict(n=n,lower=cert["lower"],upper=len(graph.nodes),best=cert["best"],comparison=comparison,
                taskErrors=cert["task_errors"],nodes=graph.nodes,outs=outs,
                rows=Path(f"models/dyck/oracle{n}.txt").read_text().splitlines(),
                raw=hist(root/"raw.aag"),optimized=hist(best),
                stages=[(s,cert["stages"][s]["ands"],cert["stages"][s]["depth"]) for s in stages])


if __name__=="__main__":
    data = [package(n) for n in (8,16)]
    Path("index.html").write_text(Path("view.template").read_text().replace("__DATA__",json.dumps(data,separators=(",",":"))))
