"""Test the tail lemma against small exact circuits with known cofactor costs."""
from tail import audit,product
from verify_lower import restrict
from check import possible
from functools import lru_cache
from itertools import combinations

@lru_cache(None)
def test_table(y):
    rows=[(y>>i&1,) for i in range(16)]
    if not audit(rows,0):return False
    # A five-gate, one-output circuit has four helpers. Require at least
    # two helpers in each cofactor, verified by exhaustive closure.
    return all(not possible(branch,1) for branch in restrict(rows,0))

def run():
    m=65535
    inp=[sum(((i>>j)&1)<<i for i in range(16)) for j in range(4)]
    total=accepted=0
    for a,b in product(range(4),repeat=2):
        for signs in product((0,m),repeat=5):
            h=(inp[0]^signs[0])&(inp[a]^signs[1])
            k=(h^signs[2])&(inp[b]^signs[3])
            for u,v in combinations(range(6),2):
                pins=inp+[h,k]
                s,t=pins[u],pins[v]^signs[4]
                p=s&(t^m)
                q=(s^m)&t
                y=(p|q)^m
                total+=1
                if len({min(w,w^m) for w in [0,*pins,p,q,y]})!=10:continue
                if not test_table(y):continue
                # The only possible use of input 0 is h. Its only successor
                # must be k and the h pin there must be complemented.
                assert 0 not in (a,b,u,v) and 4 not in (u,v) and signs[2]==m
                accepted+=1
    assert accepted>0
    print(total,accepted)

def shared_control():
    # Six gates: h, g, shared k, then a three-AND XOR.
    rows=[]
    for v in range(32):
        x,y,a,b,c=[v>>j&1 for j in range(5)]
        k=1^((x&a)|(y&b))
        rows.append((k^c,))
    live=[]
    for j in (0,1):
        direct,edges=audit(rows,j)
        assert not direct
        assert all(not possible(branch,2) for branch in restrict(rows,j))
        live.append({v for p in edges for v in p})
    assert {v&3 for v in live[0]&live[1]}=={0}
    print('shared second gate permitted when both inputs are off together')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run()
    shared_control()
