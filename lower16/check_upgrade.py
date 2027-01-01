"""Recompute extra restrictions from oracle rows, then check each unique leaf."""
import subprocess,tempfile,json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from check_residual import ROOT,replay,restrict,targets
from replay import cover,inspect

def obligations(local,need,node):
    if 'single' in node:
        j,b=node['single']
        assert b in (0,1)
        inspect(local,j)
        sub=[(restrict(local,j)[b],node['child'])]
        need-=1
    else:
        j=node['variable']
        assert cover(local,j,True)
        sub=zip(restrict(local,j),node['children'],strict=True)
        need-=2
    for rows,child in sub:
        assert len(rows)==32 and child=={'cost':need} and need==5
        cols=targets(rows)
        words=sorted(min(x,x^0xffffffff) for x in
                     (sum(int(v)<<i for i,v in enumerate(col)) for col in cols))
        yield ' '.join(map(str,[need-1,len(words),*words]))+'\n'

def exclude(case):
    assert subprocess.check_output([exe],input=case,text=True)=='0\n'

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    tree=json.loads((ROOT/'cover44.json').read_text())
    labels=(ROOT.parent/'models/dyck/oracle16.txt').read_text().splitlines()
    rows=[[c==t for c in r for t in 'PT'] for r in labels]
    proofs=json.loads((ROOT/'upgrade.json').read_text())
    assert set(proofs)=={r['path'] for r in json.loads((ROOT/'frontier.json').read_text()) if not r['proof']}
    pending=[case for p,node in proofs.items() if node
             for case in obligations(*replay(p,tree,rows),node)]
    with tempfile.TemporaryDirectory() as d:
        exe=Path(d)/'verify'
        subprocess.run(['g++','-std=c++17','-O3',ROOT/'five_check.cpp','-o',exe],check=True)
        with ThreadPoolExecutor(8) as pool:list(pool.map(exclude,sorted(set(pending))))
    print(sum(bool(v) for v in proofs.values()),len(pending),len(set(pending)))
