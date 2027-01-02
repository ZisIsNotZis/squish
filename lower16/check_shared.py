"""Rebuild first-gate candidates from row vectors and verify the improved lower bounds."""
from check_repair import targets,inspect,restrict,unique_single,cover,ROOT,json,tempfile,subprocess,Path
from itertools import product,combinations
from functools import lru_cache
from collections import Counter

def canon(col):
    return tuple(v^col[0] for v in col)

def choices(rows,n):
    known={canon(tuple((i>>j)&1 for i in range(len(rows)))) for j in range(n)}
    goals=set(targets(rows))
    while True:
        available={canon(tuple((x^a)&(y^b) for x,y in zip(u,v)))
                   for u,v in combinations(known,2) for a,b in product((0,1),repeat=2)}
        if not (available&goals)-known:break
        known.update(available&goals)
    assert goals-known
    return available-known-goals-{(0,)*len(rows)}

@lru_cache(None)
def enough(cols,k):
    if k<=0:return True
    # Pad three/four-input functions to the checker's five inputs.
    words=[sum(int(c[i%len(c)])<<i for i in range(32)) for c in cols]
    print(k-1,len(words),*words,file=proc.stdin,flush=True)
    ans=proc.stdout.readline()
    assert ans in ('0\n','1\n')
    return ans=='0\n'

def proves(rows,j,k,unique):
    halves=restrict(rows,j)
    cols=[tuple(targets(x)) for x in halves]
    try:
        inspect(rows,j)
        forced=True
    except ValueError:forced=False
    if forced and cover(rows,j,True) and all(enough(c,k-2) for c in cols):return True
    return any(enough(c,k-int(forced or (unique and unique_single(rows,j,b)))) for b,c in enumerate(cols))

def check(r,n):
    rows=[tuple((x>>i)&1 for x in r['goals']) for i in range(1<<n)]
    candidates=choices(rows,n)
    assert len(candidates)==r['candidates']
    for h in candidates:
        extended=[(*row,v) for row,v in zip(rows,h)]
        assert any(proves(extended,j,r['adaptive']-1,r.get('unique',False)) for j in range(n))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    with tempfile.TemporaryDirectory() as d:
        exe=Path(d)/'check'
        subprocess.run(['g++','-O3','-std=c++17',ROOT/'five_check.cpp','-o',exe],check=True)
        with subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as proc:
            for name,n in [('shared_first',4),('shared_five',5)]:
                results=json.loads((ROOT/(name+'.json')).read_text())
                selected=[r for r in results if r['adaptive']>r['baseline']]
                for r in selected:check(r,n)
                print(name,len(selected),sum(r['candidates'] for r in selected),flush=True)
            proc.stdin.close()
