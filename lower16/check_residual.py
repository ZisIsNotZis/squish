"""Check local counterexamples from the original predictions, without a SAT solver."""
import json,tempfile
from pathlib import Path
from replay import ROOT,targets,restrict
from aig import read
from check import possible,inspect

def check_local(rows,node):
    if 'single' in node:
        j,b=node['single']
        inspect(rows,j)
        return 1+check_local(restrict(rows,j)[b],node['child'])
    assert node=={'cost':3} and len(rows)==16
    assert not possible(rows,2)
    return 3

def verify_case(rows,record,required,tmp):
    # Reconstruct output phase and order from six-variable row columns.
    cols=targets(rows)
    words=sorted(min(v,v^((1<<64)-1)) for v in
                 (sum(int(b)<<i for i,b in enumerate(c)) for c in cols))
    path=tmp/'case.aag'
    path.write_text(record['aag'])
    g,y=read(path)
    assert len(g.inputs)==6 and len(y)==len(words)
    assert len(g.nodes)-len(words)<required
    for i in range(64):
        bits=[0]+[(i>>j)&1 for j in range(6)]
        def val(t):return bits[t//2]^(t&1)
        for a,b in g.nodes:bits.append(val(a)&val(b))
        assert [val(t) for t in y]==[(w>>i)&1 for w in words]
    return len(g.nodes)-len(words)

def replay(path,tree,rows):
    need=24
    for step in path:
        b=int(step)
        if 'single' in tree:
            j,choice=tree['single']
            assert b==choice
            tree=tree['child']
            need-=1
        else:
            j=tree['variable']
            tree=tree['children'][b]
            need-=2
        rows=restrict(rows,j)[b]
    assert len(rows)==(32768>>len(path))
    return rows,need

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    tree=json.loads((ROOT/'cover44.json').read_text())
    labels=(ROOT.parent/'models/dyck/oracle16.txt').read_text().splitlines()
    rows=[[c==t for c in r for t in 'PT'] for r in labels]
    cases=json.loads((ROOT/'residual.json').read_text())
    upgrade=json.loads((ROOT/'upgrade.json').read_text())
    assert set(cases)=={p for p,proof in upgrade.items() if not proof}
    with tempfile.TemporaryDirectory() as d:
        for path,r in cases.items():
            if r['status']=='SAT':
                local,k=replay(path,tree,rows)
                node=tree
                for b in path:
                    node=node['children'][int(b)] if 'children' in node else node['child']
                upper=verify_case(local,r,k,Path(d))
                lower=check_local(local,node)
                assert lower==upper==k-1
                print(path,k,lower,upper)
