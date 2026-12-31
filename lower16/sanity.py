"""Test the coverage lemma on every output subset of small AND DAGs."""
import sys
from pathlib import Path
from itertools import combinations,product
from functools import lru_cache
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from hidden import basis,split
from lower16.replay import cover

@lru_cache(None)
def bound(n,t,mode):
    if not t:return 0
    best=0
    rows=[tuple((x>>i)&1 for x in t) for i in range(1<<n)]
    for j in range(n):
        sub,forced,two,_=split(n,t,j,cofactor=mode)
        assert bool(two)==cover(rows,j,mode=='pin')
        if forced:
            costs=[bound(n-1,x,mode) for x in sub]
            best=max(best,1+max(costs))
            if two:best=max(best,2+min(costs))
    return best

def audit(n,depth):
    mask,inputs,free=basis(n)
    states={frozenset()}
    seen=set()
    for k in range(depth+1):
        more=set()
        for nodes in states:
            for m in range(1,k+1):
                for out in combinations(sorted(nodes),m):
                    if out in seen:continue
                    seen.add(out)
                    for mode in ('cover','pin'):
                        assert m+bound(n,out,mode)<=k,(out,k,mode)
            if k==depth:continue
            for x,y in combinations(list(inputs)+list(nodes),2):
                for a,b in product((0,mask),repeat=2):
                    z=(x^a)&(y^b)
                    z=min(z,z^mask)
                    if z not in free and z not in nodes:more.add(nodes|{z})
        states=more
    print(n,depth,len(seen))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    audit(2,4)
    audit(3,4)
