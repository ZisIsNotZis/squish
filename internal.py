"""Search exact substitutions by categorical heads under global observability."""
from pathlib import Path
from collections import Counter
import json,resource,time
from aig import Graph,read,tables,verify,sweep
from dyck import load,features
from resub.run import oracle

start=time.monotonic()
root=Path("results/internal")
root.mkdir(exist_ok=True)
mask,inputs=tables(15)
def evaluate(g):
    vals=[0,mask]
    for x in inputs:
        vals.extend([x,x^mask])
    for a,b in g.nodes:
        x=vals[a]&vals[b]
        vals.extend([x,x^mask])
    return vals
s=Graph(15)
h=features(s,*load()[:2])
sv=evaluate(s)
sources={}
for name,columns in h.items():
    if not name.endswith("_outputs"): continue
    for i,items in enumerate(columns):
        for category,t in items.items():
            for phase in (0,1):
                sources.setdefault(t^phase, (name,i,category,phase))
reference=oracle(15)
g,outs=read("results/dyck16/observable.aag")
v=evaluate(g)
known={x:t for t,x in enumerate(v)}
fresh={t:sv[t] for t in sources if sv[t] not in known}
def candidates():
    for i in range(16,len(g.nodes)+16):
        temp=v[:2*i]+[v[2*i+1],v[2*i]]
        for a,b in g.nodes[i-15:]:
            x=temp[a]&temp[b]
            temp.extend([x,x^mask])
        care=0
        for o in outs: care|=temp[o]^v[o]
        for t,x in fresh.items():
            if not ((v[2*i]^x)&care):
                yield i,t
            if not (v[2*i] & care & ~x):
                for u,y in enumerate(v[:2*i]):
                    if not (((x & y)^v[2*i])&care): yield i,(t,u,0)
            if not (v[2*i+1] & care & ~x):
                for u,y in enumerate(v[:2*i]):
                    if not (((x & y)^v[2*i+1])&care): yield i,(t,u,1)
def replace(i,t):
    net=Graph(15)
    memo={k:2*k for k in range(16)}
    def copy(z):
        j=z//2
        if j not in memo:
            a,b=s.nodes[j-16]
            memo[j]=net.and_(copy(a),copy(b))
        return memo[j]^(z&1)
    t,u,phase=t if isinstance(t,tuple) else (t,1,0)
    new=copy(t)
    mapping=[0,*net.inputs]
    def lit(x): return mapping[x//2]^(x&1)
    for j,(a,b) in enumerate(g.nodes,16):
        mapping.append((net.and_(new,lit(u))^phase) if i==j else net.and_(lit(a),lit(b)))
    return sweep(net,[lit(o) for o in outs])
scores=Counter()
best=None
for i,t in candidates():
    if isinstance(t,tuple) and (sv[t[0]] & v[t[1]]) in known: continue
    net,new=replace(i,t)
    score=len(net.nodes)
    scores[score]+=1
    if best is None or score<best["ands"]:
        dst=root/"candidate.aag"
        net.write(dst,new)
        best=dict(**verify(dst,15,reference),feature=sources[t[0] if isinstance(t,tuple) else t],gate=i,term=t)
        if best["mismatches"]: raise ValueError(best)
report=dict(physical_literals=len(sources),distinct_functions=len({sv[t] for t in sources}),
            new_functions=len(set(fresh.values())),matches=sum(scores.values()),best=best,
            histogram=dict(scores),seconds=time.monotonic()-start,peak_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
print(report)
(root/"report.json").write_text(json.dumps(report,indent=2))
