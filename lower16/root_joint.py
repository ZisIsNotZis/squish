"""Search for simultaneously chargeable hidden functions of the 904-gate DAG."""
from root_first import prepare,split,basis,json,ROOT
from itertools import combinations
from multiprocessing import Pool

def survives(branch,extra):
    t,n,j,children=branch
    extra=tuple(sorted(set(extra)-set(t)))
    if not extra:return True
    if j is None:return False
    new=tuple(sorted((*t,*extra)))
    _,s,d,_=split(n,new,j,cofactor='pin')
    if len(children)==2:
        if not d:return False
    elif not s and not split(n,new,j,cofactor='unique')[1][children[0][0]]:return False
    sub=split(n,extra,j)[0]
    return all(survives(c,sub[b]) for b,c in children)

def test(ids):
    return survives(tree,[functions[i] for i in ids])

if __name__=='__main__':
    tree,_=prepare()
    mask,inputs,_=basis(15)
    wires=(*inputs,*tree[0])
    ids=json.loads((ROOT/'root_hits.json').read_text())['front_38']
    candidates=json.loads((ROOT/'root_pairs.json').read_text())
    functions={}
    for idx in ids:
        i,a,j,b=candidates[idx]['pin']
        x=(wires[i]^(mask*a))&(wires[j]^(mask*b))
        functions[idx]=min(x,x^mask)
    counts={}
    with Pool(8) as pool:
        for k in range(len(ids),0,-1):
            cases=list(combinations(ids,k))
            passed=[c for c,r in zip(cases,pool.map(test,cases,chunksize=32)) if r]
            counts[k]=[len(cases),len(passed)]
            if passed:break
    print(counts,passed[0])
    (ROOT/'root_joint.json').write_text(json.dumps(dict(counts=counts,sets=passed))+'\n')
