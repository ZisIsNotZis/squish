"""Instrument the upstream categorical path, removing only classifier score reads."""
import ast,json,time,multiprocessing as mp
from pathlib import Path
from dyck import SOURCE,load
from aig import verify
root=Path("results/internal")
load()
tree=ast.parse(SOURCE.read_text())
tree.body=[n for n in tree.body if isinstance(n,ast.FunctionDef)]
run=next(n for n in tree.body if n.name=="run")
body=[]
for n in run.body:
    if isinstance(n,ast.Assign):
        name=n.targets[0].id
        if name=="classifier_weights" or name.endswith("_scores"): continue
        body.append(n)
        if name=="mlp_2_3_outputs": break
    elif isinstance(n,ast.FunctionDef): body.append(n)
run.body=body+ast.parse("return locals()").body
env={}
exec(compile(tree,str(SOURCE),"exec"),env)
groups={k:[tuple(x) for x in json.loads((root/f"{k}_bits.json").read_text())] for k in ("all","attn","mlp")}
idx={key:i for i,key in enumerate(groups["all"])}
keys=sorted({k for k,i,v in idx})
assert len(keys)==36
def block(start):
    bits=[0]*len(idx)
    for j in range(256):
        values=env["run"](["<s>"]+["()"[(start+j)>>b&1] for b in range(15)])
        for k in keys:
            for i,v in enumerate(values[k]):
                bits[idx[k,i,str(v)]]|=1<<j
    return bits
if __name__=="__main__":
    start=time.monotonic()
    with mp.get_context("fork").Pool(4) as pool:
        data=pool.map(block,range(0,32768,256))
    packed=[sum(w<<(i*256) for i,w in enumerate(ws)) for ws in zip(*data)]
    report={}
    for group,cols in groups.items():
        ref=[packed[idx[c]] for c in cols]
        for a in sorted(root.glob(group+"_*.aag")):
            result=verify(a,15,ref)
            if result["mismatches"]: raise ValueError(a,result)
            report[a.name]=result
    partition = {}
    for a in sorted(Path("results/partition").glob("internal_*.aag")):
        result=verify(a,15,packed)
        if result["mismatches"]: raise ValueError(a,result)
        partition[a.name]=result
    if partition:
        Path("results/partition/independent.json").write_text(json.dumps(partition,indent=2))
    report["seconds"]=time.monotonic()-start
    (root/"independent.json").write_text(json.dumps(report,indent=2))
    print(len(report)-1,report["seconds"])
