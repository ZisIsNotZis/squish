"""Rewire individual AND inputs on their full-domain observability sets."""
from collections import Counter
from pathlib import Path
import json
import numpy as np
from aig import Graph,read,sweep,tables,verify
from resub.run import oracle


def options(g,outs):
    n=len(g.inputs)
    mask,xs=tables(n)
    gates=dict(enumerate(g.nodes,n+1))
    uses=Counter(t//2 for t in outs)
    users=[set() for _ in range(n+1+len(g.nodes))]
    val=[]
    for x in [0,*xs]:
        val.extend([x,mask^x])
    for j,(a,b) in gates.items():
        x=val[a]&val[b]
        val.extend([x,mask^x])
        for t in (a,b):
            users[t//2].add(j)
            uses[t//2]+=1
    width=(1<<n)//8
    buf=np.frombuffer(b''.join(x.to_bytes(width,'little') for x in val),dtype=np.uint8)
    bits=np.unpackbits(buf.reshape(len(val),width),axis=1,bitorder='little')
    rows=[int.from_bytes(r,'little') for r in np.packbits(bits,axis=0,bitorder='little').T.copy()]
    for j,(a,b) in gates.items():
        queue=[j]
        changed={j}
        for i in queue:
            for k in users[i]-changed:
                changed.add(k)
                queue.append(k)
        pool=(1<<len(val))-1
        flipped={j:val[2*j+1]}
        def get(t):
            if t//2 in flipped:return flipped[t//2]^(mask if t&1 else 0)
            return val[t]
        for k in sorted(changed):
            pool &= ~(3<<(2*k))
            if k!=j:
                u,v=gates[k]
                flipped[k]=get(u)&get(v)
        care=0
        for o in outs:care |= get(o)^val[o]
        for t,other in [(a,b),(b,a)]:
            live=care&val[other]
            p=pool&~(1<<t)
            while p:
                r=(p&-p).bit_length()-1
                bad=(val[t]^val[r])&live
                if bad:
                    same=rows[(bad&-bad).bit_length()-1]
                    p &= ~same if (same>>r)&1 else same
                else:
                    yield j,t,r,uses[t//2],live.bit_count()
                    p^=1<<r


def rewrite(g,outs,edits):
    n=len(g.inputs)
    h=Graph(n)
    memo={i:2*i for i in range(n+1)}
    def visit(t):
        j=t//2
        if j not in memo:
            memo[j]=None
            a,b=g.nodes[j-n-1]
            memo[j]=h.and_(visit(edits.get((j,a),a)),visit(edits.get((j,b),b)))
        if memo[j] is None:raise ValueError('cycle')
        return memo[j]^(t&1)
    return sweep(h,[visit(t) for t in outs],functional=True)


def score(g,y,expected):
    mask,xs=tables(len(g.inputs))
    values=[0,*xs]
    depth=[0]*len(values)
    def get(t):
        return values[t//2]^(mask if t&1 else 0)
    for a,b in g.nodes:
        values.append(get(a)&get(b))
        depth.append(1+max(depth[a//2],depth[b//2]))
    if [get(t) for t in y]!=list(expected):return None
    return len(g.nodes),max(depth[t//2] for t in y)


def detach(g,y,expected):
    from itertools import product
    from collections import defaultdict
    by=defaultdict(lambda:defaultdict(list))
    for j,t,r,u,k in options(g,y):
        if t//2>len(g.inputs):
            by[t//2,u][j,t].append(r)
    result=[]
    for (root,u),pins in sorted(by.items()):
        if len(pins)!=u:continue
        counts=Counter()
        best=None
        for vec in product(*pins.values()):
            edits=dict(zip(pins,vec))
            try:h,z=rewrite(g,y,edits)
            except ValueError:
                counts['cycle']+=1
                continue
            cost=score(h,z,expected)
            if not cost:
                counts['mismatch']+=1
                continue
            if cost[0]>=len(g.nodes):
                counts['no_gain']+=1
                continue
            counts['accepted']+=1
            if best is None or cost<best[0]:
                best=(cost,[[j,t,r] for (j,t),r in edits.items()])
        result.append(dict(root=root,uses=u,counts=dict(counts),best=best))
    return result


def run(base):
    root=Path('results/edges')/base
    root.mkdir(parents=True,exist_ok=True)
    g,y=read('results/dyck16/'+base+'.aag')
    expected=oracle(15)
    report=[]
    while True:
        results=detach(g,y,expected)
        candidates=[r['best'] for r in results if r['best']]
        pick=min(candidates,default=None)
        report.append(dict(start=score(g,y,expected),roots=results,pick=pick))
        print(base,report[-1]['start'],len(results),pick,flush=True)
        (root/'report.json').write_text(json.dumps(report,indent=2)+'\n')
        if not pick:break
        g,y=rewrite(g,y,{(j,t):r for j,t,r in pick[1]})
        path=root/f'{len(report)}.aag'
        g.write(path,y)
        check=verify(path,15,expected)
        assert not check['mismatches'] and (check['ands'],check['depth'])==pick[0]


if __name__=='__main__':
    import sys
    run(sys.argv[1])
