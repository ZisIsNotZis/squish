"""Replay parent proofs on five inputs and verify any constructive upper bounds."""
from ancestors import collect,ROOT,json
from check_twin_proof import verify_files,Path,tempfile,subprocess
from aig import verify

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    with tempfile.TemporaryDirectory() as d:
        base=Path(d)
        subprocess.run(['gcc','-O2',ROOT.parent/'exact8/checker/drat-trim.c','-o',base/'check'],check=True)
        for i,((t,old),occ) in enumerate(sorted(collect().items())):
            folder=ROOT/'parents'/str(i)
            rec=json.loads((folder/'k6.json').read_text())
            need=7 if rec['status']=='UNSAT' else 6
            verify_files(t,folder,need,base,n=5)
            if rec['status']=='SAT':
                path=base/'witness.aag'
                path.write_text(rec['aag'])
                stats=verify(path,5,t)
                assert stats['ands']==len(t)+6 and stats['mismatches']==0
            print(i,len(occ),len(t),old,need,rec['status'])
