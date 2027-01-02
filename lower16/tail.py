"""Check the five tail inputs' restriction budgets and joint sensitivity witnesses."""
from itertools import permutations,combinations,product
from functools import lru_cache
from collections import Counter
from check45 import ROOT,read,cover,restrict,targets,json
import check45

TAIL=tuple(range(10,15))

def audit(rows,j):
    n=len(rows).bit_length()-1
    cols=targets(rows)
    free=[tuple((i>>k)&1 for i in range(len(rows))) for k in range(n)]
    pairs=[(i,i^(1<<j)) for i in range(len(rows)) if not i>>j&1]
    direct={k for k,c in enumerate(cols) if any(len({c[p[b]] for p in pairs})==1 for b in (0,1))}
    live=[p for p in pairs if any(c[p[0]]!=c[p[1]] for c in cols)
          and all(cols[k][p[0]]==cols[k][p[1]] for k in direct)]
    if not live:return
    for side in (0,1):
        def rep(c):
            return bytes(c[p[side]]^c[pairs[0][side]] for p in pairs)
        frequencies=Counter(map(rep,free+cols))
        for k,c in enumerate(cols):
            if k in direct:continue
            if frequencies[rep(c)]!=1 or len({c[p[side]] for p in live})!=2:return
    return direct,live

def original_leaves(node,path=''):
    if path in check45.overrides:node=check45.overrides[path]
    if len(path)==5:
        yield path
        return
    assert node['variable']==14-len(path) and len(node['children'])==2
    for b,c in enumerate(node['children']):
        yield from original_leaves(c,path+str(b))

def run():
    check45.sat,check45.overrides,check45.small={}, {},set()
    assert check45.proof('3120','302')==(21,24)
    assert len(set(original_leaves(read('cover44'))))==32
    labels=(ROOT.parent/'models/dyck/oracle16.txt').read_text().splitlines()
    rows=[[c==s for c in r for s in 'PT'] for r in labels]
    @lru_cache(None)
    def step(fixed,j):
        axes=[x for x in range(15) if x not in dict(fixed)]
        ids=[r for r in range(len(rows)) if all((r>>k)&1==v for k,v in fixed)]
        # Ascending free coordinates are a permutation of swap-last coordinates.
        return cover([rows[r] for r in ids],axes.index(j),True)
    orders=[]
    for order in permutations(TAIL):
        if all(step(tuple(sorted(zip(order[:i],bits))),j)
               for i,j in enumerate(order) for bits in product((0,1),repeat=i)):
            orders.append(order)
    assert set(x[0] for x in orders)==set(TAIL)
    stats={}
    active={}
    for j in TAIL:
        direct,edges=audit(rows,j)
        active[j]={v for pair in edges for v in pair}
        constants=[i for i in range(15) if i!=j and len({v>>i&1 for v in active[j]})==1]
        assert constants==[0]
        stats[j]=dict(direct=len(direct),edges=len(edges))
    intersections={}
    for i,j in combinations(TAIL,2):
        counts=[sum((v>>i&1,v>>j&1)==p for v in active[i]&active[j])
                for p in product((0,1),repeat=2)]
        assert min(counts)>0
        intersections[f'{i},{j}']=counts
    return dict(orders=len(orders),steps=step.cache_info().currsize,inputs=stats,intersections=intersections)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    result=run()
    print(result)
    (ROOT/'tail.json').write_text(json.dumps(result,indent=1)+'\n')
