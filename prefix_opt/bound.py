"""Replay the f=1 cofactor proof and the two lifting arguments."""
from pathlib import Path
import sys,subprocess,tempfile,hashlib,json,gzip
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent))
from verify_lower import targets,restrict,inspect
from aig import verify

def branch(case,checker):
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)
        data=root/case
        rec=json.loads((data/'k7_cadical195_1800000_proof.json').read_text())
        assert (rec['status'],rec['targets'],rec['hidden'],rec['witness'])==('UNSAT',8,7,case)
        for suffix in ('cnf','trim'):
            val=gzip.decompress((data/f'k7.{suffix}.gz').read_bytes())
            assert hashlib.sha256(val).hexdigest()==rec[suffix+'_digest']
            (work/suffix).write_bytes(val)
        log=subprocess.run([checker,'cnf','trim','-i'],cwd=work,capture_output=True,check=True)
        assert b's VERIFIED' in log.stdout
    return case

def check():
    if not __debug__: raise ValueError('requires assertions')
    labels=(root.parent/'models/dyck/oracle8.txt').read_text().splitlines()
    assert len(labels)==128 and all(len(r)==7 for r in labels)
    rows=[[c==t for c in line for t in 'PT'] for line in labels]
    prefix=[r[:12] for r in rows[:64]]
    assert all(r[:12]==prefix[i%64] for i,r in enumerate(rows))
    # Last bracket g forces a hidden child. At g=1 the last pair
    # contributes no new target, so both a helper and a target disappear.
    inspect(rows,6)
    assert len(targets(rows))==9
    assert targets(restrict(rows,6)[1])==targets(prefix)
    assert len(targets(prefix))==8
    opened,closed=restrict(prefix,5)
    assert opened!=closed and len(targets(closed))==8
    assert all(not x[11] for x in opened)
    assert all(x!=y for x,y in zip(opened,closed) if y[11])
    assert any(x[11] for x in closed)
    cols=[sum(int(bit)<<i for i,bit in enumerate(c)) for c in zip(*closed)]
    data=root/'closed'
    witness=verify(data/'k6.aag',5,cols)
    assert witness['ands']==14 and witness['mismatches']==0
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)
        subprocess.run(['gcc','-O2',root.parent/'exact8/checker/drat-trim.c','-o',work/'check'],check=True)
        for k in range(6):
            rec=json.loads((data/f'k{k}_cadical195_1200000_proof.json').read_text())
            assert (rec['status'],rec['targets'],rec['hidden'],rec['cuts'])==('UNSAT',8,k,False)
            for suffix in ('cnf','trim'):
                val=gzip.decompress((data/f'k{k}.{suffix}.gz').read_bytes())
                assert hashlib.sha256(val).hexdigest()==rec[suffix+'_digest']
                (work/suffix).write_bytes(val)
            log=subprocess.run(['./check','cnf','trim','-i'],cwd=tmp,capture_output=True,check=True)
            assert b's VERIFIED' in log.stdout
        from concurrent.futures import ThreadPoolExecutor
        tasks=['target',*[f'rank{i}' for i in range(7)]]
        with ThreadPoolExecutor(3) as executor:
            assert list(executor.map(lambda c:branch(c,work/'check'),tasks))==tasks
    # Fixing f removes at least one gate. The eight proof branches
    # exclude the only remaining 15-gate possibility. Lifting g adds two.
    return witness['ands']+1+1+2

if __name__=='__main__':print(check())
