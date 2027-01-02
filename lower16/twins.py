"""Compare the two residual families and test all admissible ninth double cuts."""
from frontier import ROOT,load,split
import json,multiprocessing,tempfile,contextlib
from pathlib import Path
from exact8 import synthesize as syn
from aig import tables

def attempt(task):
    t,k,*config=task
    limit,backend=config or (300000,"cadical195")
    syn.N=6
    syn.MASK,syn.X=tables(6)
    syn.oracle=lambda:t
    with tempfile.TemporaryDirectory() as d:
        syn.ROOT=Path(d)
        with contextlib.redirect_stdout(None):syn.solve(k,limit,backend,cuts=True,subsetcuts=True)
        data=json.loads(next(syn.ROOT.glob('*.json')).read_text())
        if data['status']=='SAT':data['aag']=(syn.ROOT/f'k{k}.aag').read_text()
    return data
def extend(pool,cases,results):
    hard=[(i,x) for i,(x,r) in enumerate(zip(cases,results))
          if r["cases"][0][1]>=2 and r.get("higher",r)["status"]=="UNKNOWN"]
    for (i,x),trial in zip(hard,pool.map(attempt,[(x,6,1800000,"cadical195") for i,x in hard])):
        results[i]["extended"]=trial

if __name__=='__main__':
    cases={}
    parents=[]
    for path in ('00000101','10000101'):
        t=load(15)
        node=json.loads((ROOT/'cover44.json').read_text())
        for i,b in enumerate(path):
            t=split(15-i,t,node['variable'])[0][int(b)]
            node=node['children'][int(b)]
        parents.append(set(t))
        for j in range(7):
            subs=split(7,t,j)[0]
            for b,x in enumerate(subs):
                if x:
                    cases.setdefault(x,[]).append([path,j,b])
    assert parents[1]<parents[0] and len(parents[0]-parents[1])==1
    assert any(len(v)==2 and v[0][1:]==[5,0] for v in cases.values())

    with multiprocessing.Pool(8) as pool:
        results=[dict(cases=v,**r) for v,r in zip(cases.values(),pool.map(attempt,[(x,5 if v[0][1]>=3 else 6) for x,v in cases.items()]),strict=True)]
        extra=[(i,x) for i,(x,r) in enumerate(zip(cases,results)) if r["status"]!="SAT" and r["hidden"]==5]
        for (i,x),trial in zip(extra,pool.map(attempt,[(x,6) for i,x in extra])):
            results[i]["higher"]=trial
        extend(pool,cases,results)
    print([(r['cases'],r['status']) for r in results])
    (ROOT/'twins.json').write_text(json.dumps(results,indent=1)+'\n')
