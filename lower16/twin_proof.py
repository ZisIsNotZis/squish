"""Generate and independently check uncut SAT proofs for the two hard parents."""
import os,tempfile,multiprocessing,subprocess,gzip,shutil,json,contextlib
from pathlib import Path
from frontier import ROOT,load,split
from exact8 import synthesize as syn
from aig import tables

def generate(task, *, family="twins", limit=0, n=6):
    path,t,k=task
    out=ROOT/family/path
    out.mkdir(parents=True,exist_ok=True)
    syn.N=n
    syn.MASK,syn.X=tables(n)
    syn.oracle=lambda:t
    with tempfile.TemporaryDirectory() as tmp,contextlib.chdir(tmp):
        work=Path('_private/drat')
        work.mkdir(parents=True)
        subprocess.run(['gcc','-O2',ROOT.parent/'exact8/checker/drat-trim.c','-o',work/'check'],check=True)
        syn.ROOT=Path(tmp)
        with contextlib.redirect_stdout(None):syn.solve(k,limit,'cadical195',proof=True)
        r=json.loads(next(Path(tmp).glob('*.json')).read_text())
        if r["status"]!="UNSAT":
            if r["status"]=="SAT":r["aag"]=Path(f"k{k}.aag").read_text()
            (out/f"k{k}.json").write_text(json.dumps(r,indent=1)+"\n")
            print(path,k,r["status"],flush=True)
            return
        assert r['drat_verified']
        for ext in ('cnf','trim'):
            name=f'k{k}.{ext}'
            with (work/name).open('rb') as src,gzip.open(out/(name+'.gz'),'wb',compresslevel=3) as dst:
                shutil.copyfileobj(src,dst)
        (out/f'k{k}.json').write_text(json.dumps(r,indent=1)+'\n')
        print(path,k,r['seconds'],flush=True)

if __name__=='__main__':
    tasks=[]
    for path in ('00000101','10000101'):
        t=load(15)
        node=json.loads((ROOT/'cover44.json').read_text())
        for i,b in enumerate(path):
            t=split(15-i,t,node['variable'])[0][int(b)]
            node=node['children'][int(b)]
        t=split(7,t,2)[0][0]
        for k in range(7):tasks.append((path,t,k))
    with multiprocessing.Pool(6) as pool:pool.map(generate,tasks,chunksize=1)
