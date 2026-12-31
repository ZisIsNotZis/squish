"""Adaptive gate elimination followed by unrestricted leaf synthesis."""
from pathlib import Path
import sys, json, contextlib, tempfile, os
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from hidden import load,split,basis
from exact8 import synthesize as syn
from aig import tables
from functools import lru_cache

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
@lru_cache(None)
def test(t,n,k):
    syn.N=n
    syn.MASK,syn.X=tables(n)
    syn.oracle=lambda:t
    with contextlib.redirect_stdout(None):
        syn.solve(k,30000,'cadical195')
    return json.loads((syn.ROOT/f'k{k}_cadical195_30000.json').read_text())['status']

def rank(t,n):
    mask,xs,_=basis(n)
    # Prefer residuals whose targets do not follow directly from free wires.
    have=set(xs)
    while True:
        both=have|{mask^x for x in have}
        more={min(a&b,mask^(a&b)) for a in both for b in both}.intersection(t)-have
        if not more:return len(set(t)-have),len(t)
        have.update(more)

def leaf(t,n=10,d=4):
    states={t:[]}
    while n>d:
        choices={}
        for state,path in states.items():
            for j in range(n):
                sub,forced,*_=split(n,state,j)
                if forced:
                    for b,child in enumerate(sub):
                        choices.setdefault(child,path+[[j,b]])
        n-=1
        states=dict(sorted(choices.items(),key=lambda e:len(e[0]),reverse=True)[:180])
    best=0
    for state in sorted(states,key=lambda r:rank(r,d),reverse=True)[:20]:
        k=d-2
        while k<=d+1 and test(state,d,k)=='UNSAT':
            k+=1
        if k>best:
            best=k
            result=dict(path=states[state],remaining=d,hidden=k,targets=list(state))
        if best>=d+1:break
    print('leaf',best,flush=True)
    return result

def tree(n,t):
    if n==10:return leaf(t)
    branches,forced,two,_=split(n,t,n-1)
    assert forced and two
    return dict(variable=n-1,children=[tree(n-1,b) for b in branches])

def prepare(work):
    os.chdir(work)
    syn.ROOT=Path('.')

if __name__=='__main__':
    t=load(15)
    with tempfile.TemporaryDirectory() as work:
        prepare(work)
        r=tree(15,t)
        (ROOT/'tree.json').write_text(json.dumps(r,indent=1)+'\n')
