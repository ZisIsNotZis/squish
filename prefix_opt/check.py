"""Replay prefix proofs and check witnesses against the entire pinned 8-token table."""
from pathlib import Path
import gzip,json,hashlib,tempfile,sys,subprocess
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent))
from aig import verify,tables
from lower16.check import possible

def check():
    labels=(root.parent/'models/dyck/oracle8.txt').read_text().splitlines()
    assert len(labels)==128
    result=[]
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)
        subprocess.run(['gcc','-O2',root.parent/'exact8/checker/drat-trim.c','-o',work/'check'],check=True)
        for n in range(2,7):
            data=root/str(n)
            rows=[[c==d for c in r[:n] for d in 'PT'] for r in labels[:1<<n]]
            assert all(row[:n]==labels[i%(1<<n)][:n] for i,row in enumerate(labels))
            cols=[sum(b<<i for i,b in enumerate(col)) for col in zip(*rows)]
            mask,x=tables(n)
            norm=lambda z:min(z,mask^z)
            targets=len(set(map(norm,cols))-{0,*map(norm,x)})
            k=0
            while (data/f'k{k}.trim.gz').exists():
                rec=json.loads(next(data.glob(f'k{k}_*proof.json')).read_text())
                assert rec['targets']==targets and rec['hidden']==k and rec['status']=='UNSAT'
                for suffix in ('cnf','trim'):
                    content=gzip.decompress((data/f'k{k}.{suffix}.gz').read_bytes())
                    assert hashlib.sha256(content).hexdigest()==rec[suffix+'_digest']
                    (work/suffix).write_bytes(content)
                log=subprocess.run(['./check','cnf','trim','-i'],cwd=work,capture_output=True,check=True)
                assert b's VERIFIED' in log.stdout
                k+=1
            if n<=5:
                if k:assert not possible(rows,k-1)
                r=verify(data/f'k{k}.aag',n,cols)
                assert r['ands']==targets+k
            else:r=verify(data/'prefix.aag',n,cols)
            assert r['mismatches']==0
            result.append(dict(tokens=n+1,direct_lower=targets+k,upper=r['ands'],depth=r['depth'],assignments=r['assignments']))
    return result

if __name__=='__main__':
    r=check()
    print(r)
    (root/'verified.json').write_text(json.dumps(r,indent=2)+'\n')
