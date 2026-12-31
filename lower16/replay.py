"""Replay an adaptive tree from rows, independently of the discovery SAT solver."""
if __package__:
    from .check import targets,restrict,inspect,possible
else:
    from check import targets,restrict,inspect,possible
from pathlib import Path
from functools import lru_cache
import json,sys,subprocess,tempfile
ROOT=Path(__file__).resolve().parent

def polar(rows,j):
    # Raw pairs, no packed masks. Direct output children are silent here.
    a,b=restrict(list(zip(*targets(rows))),j)
    cols=list(zip(*a)),list(zip(*b))
    direct={k for branch in cols for k,col in enumerate(branch) if len(set(col))==1}
    active=[(u,v) for u,v in zip(a,b) if u!=v and all(u[k]==v[k] for k in direct)]
    for side in (0,1):
        pairs=active
        while pairs:
            constant={k for k,col in enumerate(zip(*(p[side] for p in pairs))) if len(set(col))==1}
            kept=[(u,v) for u,v in pairs if all(u[k]==v[k] for k in constant)]
            if len(kept)==len(pairs):break
            pairs=kept
        if not pairs:return False
    return True

def cover(rows,j,pin=False):
    """Rule out routing all changes through exposed successors of one h."""
    outputs=targets(rows)
    pairs=restrict(list(zip(*outputs)),j)
    cols=[list(zip(*branch)) for branch in pairs]
    direct={k for side in cols for k,c in enumerate(side) if len(set(c))==1}
    active={r for r,(a,b) in enumerate(zip(*pairs))
            if a!=b and all(a[k]==b[k] for k in direct)}
    if not active:return False
    # Work on the original row order, including both phases of all pins.
    n=len(rows).bit_length()-1
    wires=[tuple(bool((r>>i)&1) for r in range(len(rows))) for i in range(n)]+outputs
    for on in (0,1):
        if pin:
            blocked=set()
            offcols=cols[1-on]
            for k in direct:
                wire=offcols[k]
                other=[c for l,c in enumerate(offcols) if k!=l]
                other.extend(tuple((r>>i)&1 for r in range(len(wire))) for i in range(n-1))
                if len(set(wire))==1 or any(len({a^b for a,b in zip(wire,c)})==1 for c in other):
                    blocked.add(k)
            active={r for r,(a,b) in enumerate(zip(*pairs))
                    if a!=b and all(a[k]==b[k] for k in blocked)}
        remaining=active.copy()
        for k,y in enumerate(outputs):
            if k in direct:continue
            seen={cols[on][k][r] for r in active}
            if len(seen)!=1:continue
            phase=next(iter(seen))
            for i,z in enumerate(wires):
                if i==k+n:continue
                # At h=0 the second pin must reproduce the signed output.
                off=(1-on)<<j
                flip=z[off]^y[off]^phase
                if all((w^flip)==(v^phase) if ((r>>j)&1)!=on
                       else not (v^phase) or (w^flip)
                       for r,(v,w) in enumerate(zip(y,z))):
                    remaining={r for r in remaining if cols[0][k][r]==cols[1][k][r]}
                    break
        if not remaining:return False
    return True

def verify_proof(path,solver=None,*,strong=False,five=False):
    if not __debug__:raise RuntimeError('assertions required')
    labels=(ROOT.parent/'models/dyck/oracle16.txt').read_text().splitlines()
    assert len(labels)==32768 and all(len(r)==15 and set(r)<=set('FPT') for r in labels)
    rows=[[c==t for c in r for t in 'PT'] for r in labels]
    @lru_cache(None)
    def impossible(cols,budget):
        if solver is None:return not possible(list(zip(*cols)),budget)
        values=[sum(int(v)<<i for i,v in enumerate(col)) for col in cols]
        width=32 if five else 16
        mask=(1<<width)-1
        words=[min(x,x^mask) for x in values]
        print(budget,len(words),*words,file=solver.stdin,flush=True)
        return solver.stdout.readline().strip()=='0'

    def visit(rows,node):
        if 'single' in node:
            j,b=node['single']
            assert b in (0,1)
            inspect(rows,j)
            return 1+visit(restrict(rows,j)[b],node['child'])
        if 'children' in node:
            j=node['variable']
            assert len(node['children'])==2 and (cover(rows,j,strong=='pin') if strong in ('cover','pin') else polar(rows,j) if strong else inspect(rows,j))
            return 2+min(visit(b,c) for b,c in zip(restrict(rows,j),node['children']))
        for j,b in node.get('path',[]):
            assert b in (0,1)
            inspect(rows,j)
            rows=restrict(rows,j)[b]
        if five:
            assert len(rows) in (8,16,32)
            rows=rows*(32//len(rows))
        assert len(rows)==(32 if five else 16)
        cost=node['cost']
        assert cost in ((2,3,4) if five else (3,4))
        assert impossible(tuple(targets(rows)),cost-1)
        return len(node.get('path',[]))+cost
    m=len(targets(rows))
    h=visit(rows,json.loads(path.read_text()))
    return m,h,m+h

def verified(path=ROOT/'adaptive.json',*,strong=False,five=False):
    with tempfile.TemporaryDirectory() as d:
        exe=Path(d)/'closure'
        subprocess.run(['g++','-std=c++17','-O3',*(['-DFIVE'] if five else []),ROOT/'closure.cpp','-o',exe],check=True)
        with subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as solver:
            try:
                result=verify_proof(path,solver,strong=strong,five=five)
            finally:
                solver.stdin.close()
            if solver.wait()!=0:raise RuntimeError('closure checker failed')
        return result

if __name__=='__main__':
    strong='--strong' in sys.argv or '--polar' in sys.argv
    path=ROOT/('polar.json' if '--polar' in sys.argv else 'cofactor.json' if strong else 'mixed.json' if '--mixed' in sys.argv else 'adaptive.json')
    for variant in ('cover','pin'):
        if '--'+variant in sys.argv:
            strong=variant
            path=ROOT/(variant+sys.argv[sys.argv.index('--'+variant)+1]+'.json')
    print(verify_proof(path,strong=strong) if '--python' in sys.argv else verified(path,strong=strong))
