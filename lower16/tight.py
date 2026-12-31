"""Construct and independently replay the upper witnesses of adaptive.json leaves."""
import json, subprocess, sys, tempfile
from itertools import combinations
from replay import ROOT, targets, restrict, verified

def leaves(rows,node):
    if 'single' in node:
        j,b=node['single']
        yield from leaves(restrict(rows,j)[b],node['child'])
        return
    if 'children' in node:
        for branch,child in zip(restrict(rows,node['variable']),node['children'],strict=True):
            yield from leaves(branch,child)
        return
    for j,b in node.get('path',[]):
        rows=restrict(rows,j)[b]
    assert len(rows)==16
    yield {canon(sum(v<<i for i,v in enumerate(col))) for col in targets(rows)},node['cost']

def canon(x):
    return min(x,65535-x)

def replay(goals,helpers):
    known={canon(sum(((i>>j)&1)<<i for i in range(16))) for j in range(4)}
    assert not set(helpers)&(goals|known|{0})
    # At each step find an actual pair of signed pins for the next signal.
    remaining=set(goals)
    helpers=iter(helpers)
    while remaining:
        options={canon(a&b) for x,y in combinations(known,2)
                 for a in (x,65535-x) for b in (y,65535-y)}
        direct=remaining&options
        if direct:
            known.update(direct)
            remaining-=direct
        else:
            h=next(helpers)
            assert h in options and h not in known
            known.add(h)
    assert next(helpers,None) is None

if __name__=='__main__':
    if not __debug__:raise RuntimeError("assertions required")
    assert verified()==(21,20,41)
    labels=(ROOT.parent/'models/dyck/oracle16.txt').read_text().splitlines()
    cases=list(leaves([[c==t for c in r for t in 'PT'] for r in labels],
                      json.loads((ROOT/'adaptive.json').read_text())))
    path=ROOT/'witnesses.json'
    if '--generate' in sys.argv:
        with tempfile.TemporaryDirectory() as d:
            exe=d+'/closure'
            subprocess.run(['g++','-std=c++17','-O3',ROOT/'closure.cpp','-o',exe],check=True)
            requests=''.join(' '.join(map(str,[k,len(t),*sorted(t)]))+'\n' for t,k in cases)
            lines=subprocess.check_output([exe,'--witness'],input=requests,text=True).splitlines()
            witnesses=[list(map(int,line.split()[1:])) for line in lines]
    else:
        witnesses=json.loads(path.read_text())
    for (goals,k),w in zip(cases,witnesses,strict=True):
        assert len(w)==k
        replay(goals,w)
    if '--generate' in sys.argv:
        path.write_text('[\n'+',\n'.join(json.dumps(w) for w in witnesses)+'\n]\n')
    print('Exact hidden costs:',{k:sum(len(w)==k for w in witnesses) for k in (3,4)})
