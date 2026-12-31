"""Exact synthesis of complete causal prefixes with 2--6 free inputs."""
from pathlib import Path
import tempfile,sys,contextlib,os,json,shutil,subprocess,gzip
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from exact8 import synthesize as s
from aig import tables
from hidden import normalize,split

def prefix(n):
    labels=Path(ROOT.parent/'models/dyck/oracle8.txt').read_text().splitlines()
    assert all(row[:n]==labels[i%(1<<n)][:n] for i,row in enumerate(labels))
    return [sum((row[i]==tag)<<j for j,row in enumerate(labels[:1<<n]))
            for i in range(n) for tag in 'PT']

def run(n,lo,hi,limit):
    values=prefix(n)
    s.N=n
    s.MASK,s.X=tables(n)
    s.oracle=lambda:values
    out=ROOT/str(n)
    out.mkdir(exist_ok=True)
    s.ROOT=out
    with tempfile.TemporaryDirectory() as work,contextlib.chdir(work):
        drat=Path('_private/drat')
        drat.mkdir(parents=True)
        subprocess.run(['gcc','-O2',ROOT.parent/'exact8/checker/drat-trim.c','-o',drat/'check'],check=True)
        for k in range(lo,hi+1):
            s.solve(k,limit,'cadical195',proof=True)
            r=json.loads((out/f'k{k}_cadical195_{limit}_proof.json').read_text())
            if r['status']=='SAT':break
            if r['status']=='UNSAT':
                for ext in ('trim','cnf'):
                    f=drat/f'k{k}.{ext}'
                    (out/(f.name+'.gz')).write_bytes(gzip.compress(f.read_bytes(),mtime=0))

if __name__=='__main__':
    run(*map(int,sys.argv[1:]))
