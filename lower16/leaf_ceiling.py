"""Look for matching upper witnesses across all original five-variable proof leaves."""
from shared_five import cases,ROOT,json
from multiprocessing import Pool
import tempfile,contextlib
from pathlib import Path
from exact8 import synthesize as syn
from aig import tables
from collections import Counter

def solve(task):
    t,k=task
    syn.N=5
    syn.MASK,syn.X=tables(5)
    syn.oracle=lambda:t
    with tempfile.TemporaryDirectory() as d:
        syn.ROOT=Path(d)
        with contextlib.redirect_stdout(None):syn.solve(k,200000,'cadical195')
        data=json.loads(next(syn.ROOT.glob('*.json')).read_text())
        if data['status']=='SAT':data['aag']=(syn.ROOT/f'k{k}.aag').read_text()
    return dict(goals=t,**data)

def tasks():
    return sorted((t,k) for t,k in cases().items() if any(x>>16!=x%65536 for x in t))

if __name__=='__main__':
    with Pool(8) as pool:results=pool.map(solve,tasks(),chunksize=1)
    (ROOT/'leaf_ceiling.json').write_text(json.dumps(results,indent=1)+'\n')
    print(Counter((r['hidden'],r['status']) for r in results))
