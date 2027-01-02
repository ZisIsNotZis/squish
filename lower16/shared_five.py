"""Transfer first-gate consistency to all five-input leaves of the 45 proof."""
from shared_first import first,ROOT,json,subprocess,tempfile,split,Counter,lru_cache
import check45
from multiprocessing import Pool
from functools import partial

@lru_cache(None)
def lower(t):
    for k in range(3):
        print(k,len(t),*t,file=solver.stdin,flush=True)
        answer=solver.stdout.readline()
        assert answer in ('0\n','1\n')
        if answer=='1\n':return k
    return 3

def scores(t):
    result=[]
    for j in range(5):
        sub,s,d,_=split(5,t,j,cofactor='pin')
        a,b=map(lower,sub)
        result.append(max(a+s,b+s,min(a,b)+2*d))
    return result

def study(t):
    base=max(scores(t))
    candidates=first(5,t)
    arms=[scores(tuple(sorted((*t,h)))) for h in candidates]
    return dict(goals=t,baseline=base,candidates=len(arms),
                fixed=max(base,1+max(map(min,zip(*arms)))),
                adaptive=max(base,1+min(map(max,arms))))

def batch(exe,cases):
    global solver
    with subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as solver:
        results=[study(t) for t in cases]
        solver.stdin.close()
    return results

def cases():
    check45.sat,check45.small,check45.overrides={},set(),{}
    assert check45.proof('3120','302')==(21,24)
    groups={}
    for line in check45.small:
        k,m,*t=map(int,line.split())
        t=tuple(t)
        groups[t]=max(groups.get(t,0),k+1)
    return groups

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    groups=cases()
    with tempfile.TemporaryDirectory() as d:
        exe=d+'/closure'
        subprocess.run(['g++','-std=c++17','-O3',ROOT/'closure.cpp','-o',exe],check=True)
        with Pool(8) as pool:
            results=[r for batch_rows in pool.map(partial(batch,exe),[sorted(groups)[i::8] for i in range(8)]) for r in batch_rows]
    for r in results:r['previous']=groups[tuple(r['goals'])]
    print(len(results),Counter((r['baseline'],r['fixed'],r['adaptive']) for r in results))
    print('above prior',sum(r['adaptive']>r['previous'] for r in results))
    (ROOT/'shared_five.json').write_text(json.dumps(results,indent=1)+'\n')
