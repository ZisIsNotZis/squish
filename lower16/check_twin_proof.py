"""Recreate CNFs from the original label rows and replay reduced DRAT with no SAT search."""
from check_residual import ROOT,replay,targets,restrict,inspect,json,Path,tempfile
from replay import cover
from exact8 import synthesize as syn
from aig import tables
import gzip,subprocess,shutil,contextlib,io
from unittest.mock import patch

class Encoded(Exception):pass

class Capture:
    def __init__(self,**kwargs):
        assert not kwargs['with_proof']
        self.clauses=[]
    def add_clause(self,c):self.clauses.append(c)
    def nof_clauses(self):return len(self.clauses)
    def solve(self):raise Encoded(self.clauses)

def encode(t,k,n=6):
    syn.N=n
    syn.MASK,syn.X=tables(n)
    syn.oracle=lambda:t
    log=io.StringIO()
    try:
        with patch.object(syn,'Solver',Capture),contextlib.redirect_stdout(log):
            syn.solve(k,0,'cadical195')
    except Encoded as e:
        clauses=e.args[0]
        _,variables,count=map(int,log.getvalue().split())
        assert count==len(clauses)
        return (f'p cnf {variables} {count}\n'+''.join(' '.join(map(str,c))+' 0\n' for c in clauses)).encode()
    raise AssertionError

def check(path,rows,tree,base):
    branch,node=rows,tree
    for bit in path:
        j=node["variable"]
        assert cover(branch,j,True)
        branch=restrict(branch,j)[int(bit)]
        node=node["children"][int(bit)]
    local,need=replay(path,tree,rows)
    assert need==8 and len(local)==128
    inspect(local,2)
    cols=targets(restrict(local,2)[0])
    t=sorted(min(x,x^((1<<64)-1)) for x in
             (sum(int(bit)<<i for i,bit in enumerate(c)) for c in cols))
    folder=ROOT/'twins'/path
    verify_files(t,folder,7,base)

def verify_files(t,folder,need,base,n=6):
    path=folder.name
    for k in range(need):
        cnf=encode(t,k,n)
        assert gzip.decompress((folder/f'k{k}.cnf.gz').read_bytes())==cnf
        (base/'input').write_bytes(cnf)
        with gzip.open(folder/f'k{k}.trim.gz','rb') as src,(base/'proof').open('wb') as dst:
            shutil.copyfileobj(src,dst)
        r=subprocess.run(['./check','input','proof','-i'],cwd=base,capture_output=True)
        assert r.returncode==0 and b's VERIFIED' in r.stdout,(path,k,r.stdout[-300:])
        print(path,k,'verified',flush=True)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    labels=(ROOT.parent/'models/dyck/oracle16.txt').read_text().splitlines()
    assert len(labels)==32768 and all(len(r)==15 and set(r)<=set('FPT') for r in labels)
    rows=[[c==t for c in r for t in 'PT'] for r in labels]
    tree=json.loads((ROOT/'cover44.json').read_text())
    with tempfile.TemporaryDirectory() as d:
        base=Path(d)
        subprocess.run(['gcc','-O2',ROOT.parent/'exact8/checker/drat-trim.c','-o',base/'check'],check=True)
        for path in ('00000101','10000101'):check(path,rows,tree,base)
    remaining=json.loads((ROOT/'residual.json').read_text())
    for name in ('repair','flex7','flex6','flex5','unique'):
        data=json.loads((ROOT/(name+'.json')).read_text())
        prefixes=tuple(p for p,r in data.items() if r)
        remaining={p:r for p,r in remaining.items() if not p.startswith(prefixes)}
    remaining={p:r for p,r in remaining.items() if not p.startswith(('00000101','10000101'))}
    assert len(remaining)==13 and all(r['status']=='UNKNOWN' for r in remaining.values())
    print('remaining after earlier certificates:',list(remaining))
