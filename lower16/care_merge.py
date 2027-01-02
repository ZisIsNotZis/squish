"""Merge equivalent internal signals on the live branch and repair observable outputs."""
import avoid as a
from aig import Graph,sweep,read
from multiprocessing import Pool
import json

def optimize(task):
    name,mode=task
    g,out=read(a.ROOT.parent/'results/dyck16'/(name+'.aag'))
    mask=a.mask
    care=mask^a.inputs[0]
    def key(x):return min(x&care,care&~x)
    h=Graph(15)
    idx=[0,*h.inputs]
    vals=[0,*a.inputs]
    known={key(v):i*2 for i,v in enumerate(vals) if i!=1}
    def get(x):return idx[x//2]^(x&1)
    def val(x):return vals[x//2]^(mask if x&1 else 0)
    count=seen=0
    for x,y in g.nodes:
        u,v=get(x),get(y)
        z=val(u)&val(v)
        k=key(z)
        if k in known:
            w=known[k]
            w^=int(bool((z^val(w))&care))
            if z!=val(w):
                if mode>>seen&1:count+=1
                else:
                    w=h.and_(u,v)
                    if w//2==len(vals):vals.append(z)
                seen+=1
        else:
            w=h.and_(u,v)
            if w//2==len(vals):vals.append(z)
            known[k]=w
        assert not (val(w)^z)&care
        idx.append(w)
    fixed=[get(x) if val(get(x))==t else h.and_(3,get(x)^b)^b for x,t,b in zip(out,a.expected,a.off,strict=True)]
    graph,outputs=sweep(h,fixed,True)
    stats=a.measure(graph,outputs)
    if stats[1]<904:graph.write(a.ROOT/(name+str(mode)+'_care.aag'),outputs)
    return dict(seen=seen,source=len(g.nodes),merged=count,hits=stats[0],ands=stats[1],depth=stats[2])

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    stages=json.loads((a.ROOT.parent/'results/dyck16/certificate.json').read_text())['stages']
    names=[name for name,r in stages.items() if r['ands']<=1100]
    tasks=[(name,mode) for name in names for mode in range(8)]
    with Pool(8,initializer=a.setup) as pool:data={name+"_"+str(mode):r for (name,mode),r in zip(tasks,pool.map(optimize,tasks),strict=True)}
    print(len(data),min((r['ands'],name) for name,r in data.items()),sum(r['ands']<r['source'] for r in data.values()))
    (a.ROOT/'care_merge.json').write_text(json.dumps(data,indent=1)+'\n')
