"""Test whether the remaining seven-input parents themselves fit seven helpers."""
from frontier import ROOT,split,load
import json,multiprocessing,tempfile,contextlib
from pathlib import Path
from exact8 import synthesize as syn
from aig import tables

def attempt(path):
    t=load(15)
    node=json.loads((ROOT/'cover44.json').read_text())
    for i,b in enumerate(path):
        t=split(15-i,t,node['variable'])[0][int(b)]
        node=node['children'][int(b)]
    syn.N=7
    syn.MASK,syn.X=tables(7)
    syn.oracle=lambda:t
    with tempfile.TemporaryDirectory() as d:
        syn.ROOT=Path(d)
        with contextlib.redirect_stdout(None):syn.solve(7,400000,'cadical195')
        data=json.loads((syn.ROOT/'k7_cadical195_400000.json').read_text())
        if data['status']=='SAT':data['aag']=(syn.ROOT/'k7.aag').read_text()
    return path,data

if __name__=='__main__':
    paths=[p for p,v in json.loads((ROOT/'reroute.json').read_text()).items() if not v]
    with multiprocessing.Pool(3) as pool:results=dict(pool.map(attempt,paths))
    print({p:r['status'] for p,r in results.items()})
    (ROOT/'parent_sat.json').write_text(json.dumps(results,indent=1)+'\n')
