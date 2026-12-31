"""Reduce combinational depth by reassociation and observable pin replacement."""
from collections import Counter
from heapq import heapify,heappop,heappush
from pathlib import Path
import json
from aig import Graph,read,sweep,verify
from edge_share import options,rewrite,score,oracle


def balance(g,y):
    n=len(g.inputs)
    uses=Counter(x//2 for pair in g.nodes for x in pair)
    uses.update(t//2 for t in y)
    h=Graph(n)
    levels=[0]*(n+1)
    memo={i:2*i for i in range(n+1)}
    def leaves(t):
        if t&1 or t//2<=n or uses[t//2]>1:
            yield visit(t)
        else:
            for a in g.nodes[t//2-n-1]:yield from leaves(a)
    def visit(t):
        i=t//2
        if i not in memo:
            heap=[(levels[v//2],v) for a in g.nodes[i-n-1] for v in leaves(a)]
            heapify(heap)
            while len(heap)>1:
                d,a=heappop(heap)
                e,b=heappop(heap)
                c=h.and_(a,b)
                if c//2==len(levels):levels.append(1+max(d,e))
                heappush(heap,(levels[c//2],c))
            memo[i]=heap[0][1]
        return memo[i]^(t&1)
    return sweep(h,[visit(t) for t in y],True)


def metric(g,y):
    d=[0]*(1+len(g.inputs))
    for a,b in g.nodes:d.append(1+max(d[a//2],d[b//2]))
    return (len(g.nodes),max(d),sum(d)),d


def lower(g,y,expected,rng=None,neutral=False):
    _,d=metric(g,y)
    choices={}
    candidates={}
    for j,t,r,u,k in options(g,y):
        if rng is not None:
            if d[r//2]<d[t//2]+int(neutral):candidates.setdefault((j,t),[]).append(r)
            continue
        if d[r//2]>=d[t//2]:continue
        key=(j,t)
        if key not in choices or d[r//2]<d[choices[key]//2]:choices[key]=r
    if rng is not None:
        choices={k:rng.choice(v) for k,v in candidates.items() if rng.random()<0.4}
    # Joint rewrites can invalidate each other's care conditions. Split
    # failed batches. Random walks may also keep equal-area moves.
    current=(g,y)
    edits={}
    def attempt(items):
        nonlocal current,edits
        if not items:return
        trial={**edits,**dict(items)}
        h,z=rewrite(g,y,trial)
        if ((metric(h,z)[0]<metric(*current)[0] if rng is None else
             len(h.nodes)<=len(current[0].nodes)) and score(h,z,expected)):
            current=(h,z)
            edits=trial
        elif len(items)>1:
            mid=len(items)//2
            attempt(items[:mid])
            attempt(items[mid:])
    attempt(sorted(choices.items(),key=lambda x:-d[x[0][0]]))
    return current, len(choices),len(edits)


def run(base,mode):
    path=Path('results/dyck16')/(base+'.aag')
    g,y=read(path)
    expected=oracle(15)
    root=Path('results/depth')/(base+'-'+mode)
    root.mkdir(parents=True,exist_ok=True)
    history=[]
    while True:
        old=metric(g,y)[0]
        record=dict(start=old)
        if mode!='pin':
            h,z=balance(g,y)
            record['balance']=metric(h,z)[0]
            if record['balance']<old:g,y=h,z
        if mode!='balance':
            (g,y),total,used=lower(g,y,expected)
            record.update(eligible=total,applied=used)
        cost=metric(g,y)[0]
        assert score(g,y,expected)==cost[:2]
        record['end']=cost
        history.append(record)
        if cost==old:break
        path=root/f'{len(history)}.aag'
        g.write(path,y)
        assert not verify(path,15,expected)['mismatches']
    (root/'report.json').write_text(json.dumps(history,indent=2)+'\n')
    print(base,mode,len(history),cost,flush=True)


if __name__=='__main__':
    import sys
    for mode in ['balance','pin','both']:run(sys.argv[1],mode)
