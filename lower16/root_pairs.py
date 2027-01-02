"""Expose any hidden AND of signed input or target pins, irrespective of its rank."""
from root_first import prepare,test,ROOT,json,Counter,basis
from itertools import combinations,product
from multiprocessing import Pool

def trial(h):
    return test(tree,h)

def pairs(t):
    mask,inputs,free=basis(15)
    wires=(*inputs,*t)
    representations={}
    for i,j in combinations(range(len(wires)),2):
        for a,b in product((0,1),repeat=2):
            z=(wires[i]^(mask*a))&(wires[j]^(mask*b))
            h=min(z,z^mask)
            if h not in free and h not in t:
                representations.setdefault(h,[]).append((i,a,j,b))
    return representations

if __name__=='__main__':
    tree,hs=prepare()
    candidates=pairs(tree[0])
    old=dict(zip(hs,json.loads((ROOT/'root_first.json').read_text()),strict=True))
    assert set(old)<=set(candidates)
    extra=sorted(set(candidates)-set(old))
    with Pool(8) as pool:old.update(zip(extra,pool.map(trial,extra,chunksize=8),strict=True))
    results=[dict(pin=pins[0],stop=old[h]) for h,pins in candidates.items()]
    print(len(results),Counter(old.values()))
    (ROOT/'root_pairs.json').write_text(json.dumps(results,separators=(',',':'))+'\n')
