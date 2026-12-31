"""Independent finite hitting-set proof via branch and bound, without an SMT solver."""
from pathlib import Path
from functools import lru_cache
import json
from aig import read,tables
def simulate(path):
    g,o=read(path)
    mask,x=tables(15)
    v=[0,mask]
    for t in x:v.extend([t,t^mask])
    for a,b in g.nodes:
        y=v[a]&v[b]
        v.extend([y,y^mask])
    return [v[t] for t in o]
root=Path("results/internal")
labels=Path("models/dyck/oracle16.txt").read_text().splitlines()
cols=json.loads((root/"all_bits.json").read_text())
words=[t.to_bytes(4096,"little") for t in simulate(root/"all_raw.aag")]
def reduce_sets(xs):
    keep=[]
    for a in sorted(set(xs),key=lambda t:(t.bit_count(),t)):
        if not any(a&b==b for b in keep): keep.append(a)
    return tuple(keep)
@lru_cache(None)
def possible(xs,k):
    if not xs: return k>=0
    used=0
    limit=k
    for a in xs:
        if not a&used:
            used|=a
            limit-=1
            if limit<0:return False
    a=xs[0]
    while a:
        b=a&-a
        if possible(tuple(y for y in xs if not y&b),k-1): return True
        a^=b
    return False
proofs=json.loads((root/"support.json").read_text())
assert len(proofs)==15
for pos,p in enumerate(proofs,1):
    idx=[(k,w) for (k,i,c),w in zip(cols,words) if i==pos]
    names=sorted({k for k,w in idx}|{"tokens"})
    assert len(names)==37 and pos==p["pos"]
    selected=set(p["selected"])
    assert len(selected)==p["minimum"] and selected<=set(names)
    cuts=[]
    for x,y in p["witnesses"]:
        assert labels[x][pos-1]!=labels[y][pos-1]
        diff={k for k,w in idx if ((w[x//8]>>(x%8))^(w[y//8]>>(y%8)))&1}
        if (x^y)>>(pos-1)&1:diff.add("tokens")
        assert diff&selected
        cuts.append(sum(1<<names.index(k) for k in diff))
    assert not possible(reduce_sets(cuts),len(selected)-1)
    active=[w for k,w in idx if k in selected]
    seen={}
    for x,s in enumerate(labels):
        key=bytes((w[x//8]>>(x%8))&1 for w in active)
        if "tokens" in selected:key+=bytes([(x>>(pos-1))&1])
        assert seen.setdefault(key,s[pos-1])==s[pos-1]
    print(pos,len(selected),len(seen),flush=True)
