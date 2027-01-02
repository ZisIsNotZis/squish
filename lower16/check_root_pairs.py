"""Check root exclusions from original columns, without hidden.split or search."""
import json
from functools import lru_cache
from itertools import combinations,product
from collections import Counter
import check45
from verify_lower import targets,restrict

@lru_cache(None)
def inputs(n):
    return tuple(int.from_bytes(bytes((i>>j)&1 for i in range(1<<n)),'little') for j in range(n))

@lru_cache(None)
def mask(n):return int.from_bytes(b'\1'*(1<<n),'little')
def polar(x,n):return min(x,x^mask(n))

@lru_cache(None)
def indices(n,j):
    return restrict(list(range(1<<n)),j)

def halves(x,n,j):
    raw=x.to_bytes(1<<n,'little')
    if j==n-1:
        mid=len(raw)//2
        return int.from_bytes(raw[:mid],'little'),int.from_bytes(raw[mid:],'little')
    return tuple(int.from_bytes(bytes(raw[i] for i in idx),'little') for idx in indices(n,j))

def valid(pairs,n,j,branches):
    m=mask(n-1)
    direct={i for i,(a,b) in enumerate(pairs) if a in (0,m) or b in (0,m)}
    delta=[a^b for a,b in pairs]
    change=0
    for d in delta:change|=d
    def active(blocked):
        r=change
        for k in blocked:r &= ~delta[k]
        return r
    def eligible(b):
        cols=Counter(polar(p[b],n-1) for p in pairs)
        free={0,*map(lambda x:polar(x,n-1),inputs(n-1))}
        return {i for i in direct if polar(pairs[i][b],n-1) in free or cols[polar(pairs[i][b],n-1)]>1}
    if len(branches)==1:return bool(active(eligible(branches[0][0])))
    if not active(direct):return False
    sources=(*pairs,*pin_pairs(n,j))
    for off in (0,1):
        live=active(eligible(off))
        missing=live
        for k,p in enumerate(pairs):
            if k in direct:continue
            for phase in (0,m):
                if (p[1-off]^phase)&live:continue
                # A signed second pin is fixed up to phase by the off side.
                for i,z in enumerate(sources):
                    if i==k:continue
                    sign=z[off]^p[off]^phase
                    if sign in (0,m) and not (p[1-off]^phase)&~(z[1-off]^sign):
                        missing &= ~delta[k]
                        break
        if not missing:return False
    return True

@lru_cache(None)
def pin_pairs(n,j):
    return tuple(halves(x,n,j) for x in inputs(n))

def build(rows,node,path=''):
    if path is not None and path in check45.overrides:
        return build(rows,check45.overrides[path],None)
    n=len(rows).bit_length()-1
    t=tuple(int.from_bytes(bytes(c),'little') for c in targets(rows))
    known={0,*[polar(x,n) for x in (*inputs(n),*t)]}
    if 'children' in node:
        j=node['variable']
        children=list(enumerate(node['children']))
    elif 'single' in node:
        j,b=node['single']
        children=[(b,node['child'])]
    elif node.get('path'):
        (j,b),*rest=node['path']
        children=[(b,dict(path=rest))]
    else:return n,known,None,(),[]
    sub=restrict(rows,j)
    return n,known,j,tuple(halves(x,n,j) for x in t),[
        (b,build(sub[b],c,None if path is None else path+str(b))) for b,c in children]

def verify(tree,h):
    n,known,j,pairs,branches=tree
    if polar(h,n) in known:return True
    if j is None:return False
    p=halves(h,n,j)
    return valid((*pairs,p),n,j,branches) and all(verify(c,p[b]) for b,c in branches)

def joint(tree,signals):
    n,known,j,pairs,branches=tree
    extra={polar(v,n) for v in signals}-known
    if not extra:return True
    if j is None:return False
    cols=[halves(x,n,j) for x in extra]
    return valid((*pairs,*cols),n,j,branches) and all(joint(c,[p[b] for p in cols]) for b,c in branches)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    check45.sat,check45.overrides,check45.small={}, {},set()
    assert check45.proof('3120','302')==(21,24)
    raw=(check45.ROOT.parent/'models/dyck/oracle16.txt').read_text().splitlines()
    rows=[[c==t for c in r for t in 'PT'] for r in raw]
    tree=build(rows,check45.read('cover44'))
    m=mask(15)
    t=sorted(polar(int.from_bytes(bytes(c),'little'),15) for c in targets(rows))
    wires=(*inputs(15),*t)
    def gate(i,a,j,b):
        return polar((wires[i]^(a*m))&(wires[j]^(b*m)),15)
    allpins={(i,a,j,b):gate(i,a,j,b) for i,j in combinations(range(len(wires)),2)
             for a,b in product((0,1),repeat=2)}
    known=set(range(15))
    while True:
        available={v for (i,a,j,b),v in allpins.items() if i in known and j in known}
        more={i for i in range(15,len(wires)) if wires[i] in available}-known
        if not more:break
        known.update(more)
    first=sorted(available-tree[1])
    records=check45.read('root_pairs')
    outcomes={gate(*r['pin']):r['stop']==0 for r in records}
    assert len(records)==len(outcomes) and set(outcomes)==set(allpins.values())-tree[1]
    assert [outcomes[x] for x in first]==[not x for x in check45.read('root_first')]
    for h,passed in outcomes.items():
        if passed:assert verify(tree,h)
    print('first',len(first),sum(outcomes[x] for x in first),'all',len(outcomes),sum(outcomes.values()))
    for j in range(10,15):
        candidates={p:h for p,h in allpins.items() if j in p[::2] and h in outcomes}
        remaining=[p for p,h in candidates.items() if not outcomes[h]]
        print(j,len(candidates),remaining)
    selected=check45.read('root_joint')['sets']
    hits=check45.read('root_hits')['front_38']
    for subset in selected:
        functions={gate(*records[i]['pin']) for i in subset}
        assert set(subset)<=set(hits) and len(functions)==10
        assert joint(tree,functions)
    print('verified joint exclusions',len(selected))
