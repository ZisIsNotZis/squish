"""Offline experiment reader. No server, remote script, or external data requests."""
import json
from pathlib import Path
from aig import read
from visualize import draw


SNIPPET_GATES = 56


def output_snippet(graph, output, n, limit=SNIPPET_GATES):
    """Keep the nearest gates to one output and expose cut wires as boundaries."""
    nodes = graph.nodes
    root = output // 2
    seen = set()
    queue = [root] if root > n else []
    # Breadth-first reverse traversal keeps the displayed region close to the root.
    for wire in queue:
        if wire in seen or len(seen) >= limit:
            continue
        seen.add(wire)
        a, b = nodes[wire - n - 1]
        for lit in (a, b):
            parent = lit // 2
            if parent > n and parent not in seen:
                queue.append(parent)
    selected = sorted(seen)
    deps = set()
    stack = [root]
    while stack:
        wire = stack.pop()
        if wire <= n or wire in deps:
            continue
        deps.add(wire)
        a, b = nodes[wire - n - 1]
        stack.extend((a // 2, b // 2))
    return {
        "root": output,
        "deps": len(deps),
        "nodes": [[i, *nodes[i - n - 1]] for i in selected],
    }


def package(n):
    root = Path(f"results/dyck{n}")
    cert = json.loads((root/"certificate.json").read_text())
    best = root/(cert["best"]+".aag")
    draw(best)
    graph,outs = read(best)
    raw_graph, raw_outs = read(root/"raw.aag")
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
        stages.extend(["delta_backward_sat","llm_sat","control_PV10_sat","round15_compress","observable","unordered","paired","refined","shallow","regroup"])
    else:
        stages.append("round0_compress")
    if n==16:
        stages.extend(["edges_short","edges","partial_mid"])
        stages.extend(["partial_short","partial","balanced_short","balanced"])
        frontier=json.loads(Path("results/depth/frontier.json").read_text())
        other=frontier[-1]["name"]
        stages.extend(r["name"] for r in reversed(frontier) if r["name"]!=cert["best"])
    stages.append(cert["best"])
    comparison = None
    if n==16:
        comparison = [
            [other, cert["stages"][other]["ands"], cert["stages"][other]["depth"]],
            [cert["best"], cert["stages"][cert["best"]]["ands"], cert["stages"][cert["best"]]["depth"]],
        ]
    barriers = Path(f"results/barriers/n{n}")
    trials = json.loads((barriers/"report.json").read_text())["trials"]
    pinned = json.loads((barriers/"pinned.json").read_text())["7"]
    boundary = [trials["sat_7"]["ands"],pinned["full"]["ands"],trials["sat_0"]["ands"]]
    snippets = []
    for pos in range(n - 1):
        pair = []
        for bit in range(2):
            index = pos * 2 + bit
            pair.append({
                "raw": output_snippet(raw_graph, raw_outs[index], len(raw_graph.inputs)),
                "best": output_snippet(graph, outs[index], len(graph.inputs)),
            })
        snippets.append(pair)
    return dict(n=n,lower=cert["lower"],upper=len(graph.nodes),best=cert["best"],comparison=comparison,
                taskErrors=cert["task_errors"],nodes=graph.nodes,outs=outs,
                snippets=snippets,boundary=boundary,
                rows=Path(f"models/dyck/oracle{n}.txt").read_text().splitlines(),
                raw=hist(root/"raw.aag"),optimized=hist(best),
                stages=[(s,cert["stages"][s]["ands"],cert["stages"][s]["depth"]) for s in stages])


if __name__=="__main__":
    data = [package(n) for n in (8,16)]
    import base64
    chart = base64.b64encode(Path("results/long/scale.svg").read_bytes()).decode()
    page = Path("view.template").read_text().replace("results/long/scale.svg","data:image/svg+xml;base64,"+chart)
    Path("index.html").write_text(page.replace("__DATA__",json.dumps(data,separators=(",",":"))))
