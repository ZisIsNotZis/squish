"""Measure cross-restriction consistency of the first hidden AND on exact leaves."""
from tight import leaves,ROOT,json,subprocess,tempfile,combinations
from hidden import basis,split
from functools import lru_cache
from collections import Counter

def first(n,t):
    mask,inputs,free=basis(n)
    known=set(inputs)
    while True:
        choices={min(x,y) for u,v in combinations(sorted(known),2)
                 for a in (u,u^mask) for b in (v,v^mask)
                 for x in (a&b,) for y in (x^mask,)}
        new=choices.intersection(t)-known
        if not new:break
        known.update(new)
    if known.issuperset(t):return ()
    return tuple(sorted(choices-free-set(t)))

@lru_cache(None)
def lower(t):
    # Three-input restriction, padded by one ignored bit. Any implementation
    # with a dummy input can specialize it to zero at no additional cost.
    for k in range(4):
        print(k,len(t),*(x|(x<<8) for x in t),file=solver.stdin,flush=True)
        answer=solver.stdout.readline()
        assert answer in ('0\n','1\n')
        if answer=='1\n':return k
    return 4

def scores(t,unique):
    result=[]
    for j in range(4):
        sub,s,d,_=split(4,t,j,cofactor='pin')
        left,right=split(4,t,j,cofactor="unique")[1] if unique else (s,s)
        a,b=map(lower,sub)
        result.append(max(a+left,b+right,min(a,b)+2*d))
    return result

def study(t,cost,unique):
    baseline=max(scores(t,unique))
    candidates=first(4,t)
    arms=[scores(tuple(sorted((*t,h))),unique) for h in candidates]
    fixed=1+max(map(min,zip(*arms)))
    adaptive=1+min(map(max,arms))
    assert max(baseline,fixed,adaptive)<=cost
    return dict(unique=unique,goals=t,exact=cost,baseline=baseline,candidates=len(arms),
                fixed=max(baseline,fixed),adaptive=max(baseline,adaptive))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    labels=(ROOT.parent/'models/dyck/oracle16.txt').read_text().splitlines()
    rows=[[c==t for c in r for t in 'PT'] for r in labels]
    cases=Counter((tuple(sorted(t)),cost) for t,cost in leaves(rows,json.loads((ROOT/'adaptive.json').read_text())))
    with tempfile.TemporaryDirectory() as tmp:
        exe=tmp+'/closure'
        subprocess.run(['g++','-std=c++17','-O3',ROOT/'closure.cpp','-o',exe],check=True)
        with subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as solver:
            results=[dict(study(t,cost,u),multiplicity=m) for (t,cost),m in sorted(cases.items()) for u in (False,True)]
            solver.stdin.close()
    print(len(results),sum(cases.values()),Counter((r['unique'],r['exact'],r['baseline'],r['fixed'],r['adaptive']) for r in results))
    (ROOT/'shared_first.json').write_text(json.dumps(results,indent=1)+'\n')
