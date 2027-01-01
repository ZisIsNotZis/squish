"""Try to refute the required six-variable helper counts by construction."""
from frontier import ROOT,load,prefixes
import json,multiprocessing as mp,tempfile,contextlib
from exact8 import synthesize as syn
from aig import tables
from pathlib import Path

def try_case(case):
    path,t,need=case
    syn.N=6
    syn.MASK,syn.X=tables(6)
    syn.oracle=lambda:t
    k=need-1
    with tempfile.TemporaryDirectory() as tmp:
        syn.ROOT=Path(tmp)
        with contextlib.redirect_stdout(None):syn.solve(k,40000,'cadical195')
        data=json.loads((syn.ROOT/f'k{k}_cadical195_40000.json').read_text())
        if data['status']=='SAT':
            data['aag']=(syn.ROOT/f'k{k}.aag').read_text()
    return path,data

if __name__=='__main__':
    todo={p for p,r in json.loads((ROOT/'upgrade.json').read_text()).items() if not r}
    tree=json.loads((ROOT/'cover44.json').read_text())
    cases=[x for x in prefixes(load(15),15,24,tree,'') if x[0] in todo]
    with mp.Pool(6) as pool:results=dict(pool.map(try_case,cases,chunksize=1))
    (ROOT/'residual.json').write_text(json.dumps(results,indent=1)+'\n')
    from collections import Counter
    print(Counter((x['hidden'],x['status']) for x in results.values()))
