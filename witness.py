"""Recheck the 21-channel theorem against the 548-gate network and show paired inputs."""
import json
from verify_support import root,simulate,labels,cols,names
j=json.loads((root/"joint.json").read_text())
signals=[t.to_bytes(4096,"little") for t in simulate(root/"all_bdd_sat.aag")]
positions={}
for p in range(1,16):
    positions[p]=[(k,v,t) for (k,i,v),t in zip(cols,signals) if i==p]
def row(p,x):
    r={k:v for k,v,w in positions[p] if w[x//8]>>(x%8)&1}
    r["tokens"]="()"[x>>(p-1)&1]
    assert len(r)==37
    return r
picked=set(j["selected"])
assert len(picked)==21
pairs=[]
used=set()
for p,x,y in j["witnesses"]:
    a,b=row(p,x),row(p,y)
    diff=sorted(k for k in a if a[k]!=b[k])
    assert labels[x][p-1]!=labels[y][p-1] and picked.intersection(diff)
    separate=not used.intersection(diff)
    if separate:used.update(diff)
    pairs.append(dict(position=p,x=x,y=y,first=labels[x][p-1],second=labels[y][p-1],different=diff,disjoint=separate))
assert sum(r["disjoint"] for r in pairs)==21
for p in range(1,16):
    seen={}
    for x in range(1<<p):
        r=row(p,x)
        key=tuple(r[k] for k in j["selected"])
        assert seen.setdefault(key,labels[x][p-1])==labels[x][p-1]
    for x,s in enumerate(labels):
        assert s[p-1]==labels[x% (1<<p)][p-1]
(root/"pairs.json").write_text(json.dumps(pairs,indent=2))
print(pairs[0])
