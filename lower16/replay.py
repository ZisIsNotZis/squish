"""Replay an adaptive tree from rows, independently of the discovery SAT solver."""
if __package__:
    from .check import targets,restrict,inspect,possible
else:
    from check import targets,restrict,inspect,possible
from pathlib import Path
from functools import lru_cache
import json,sys,subprocess,tempfile
ROOT=Path(__file__).resolve().parent

def verify_proof(path,solver=None):
    if not __debug__:raise RuntimeError('assertions required')
    labels=(ROOT.parent/'models/dyck/oracle16.txt').read_text().splitlines()
    assert len(labels)==32768 and all(len(r)==15 and set(r)<=set('FPT') for r in labels)
    rows=[[c==t for c in r for t in 'PT'] for r in labels]
    @lru_cache(None)
    def impossible(cols,budget):
        if solver is None:return not possible(list(zip(*cols)),budget)
        values=[sum(int(v)<<i for i,v in enumerate(col)) for col in cols]
        words=[min(x,x^65535) for x in values]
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
            assert len(node['children'])==2 and inspect(rows,j)
            return 2+min(visit(b,c) for b,c in zip(restrict(rows,j),node['children']))
        for j,b in node.get('path',[]):
            assert b in (0,1)
            inspect(rows,j)
            rows=restrict(rows,j)[b]
        assert len(rows)==16
        cost=node['cost']
        assert cost in (3,4)
        assert impossible(tuple(targets(rows)),cost-1)
        return len(node['path'])+cost
    m=len(targets(rows))
    h=visit(rows,json.loads(path.read_text()))
    return m,h,m+h

def verified(path=ROOT/'adaptive.json'):
    with tempfile.TemporaryDirectory() as d:
        exe=Path(d)/'closure'
        subprocess.run(['g++','-std=c++17','-O3',ROOT/'closure.cpp','-o',exe],check=True)
        with subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as solver:
            try:
                result=verify_proof(path,solver)
            finally:
                solver.stdin.close()
            if solver.wait()!=0:raise RuntimeError('closure checker failed')
        return result

if __name__=='__main__':
    path=ROOT/('mixed.json' if '--mixed' in sys.argv else 'adaptive.json')
    print(verify_proof(path) if '--python' in sys.argv else verified(path))
