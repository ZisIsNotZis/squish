"""Replay all distinct six-variable certificates against every original prefix."""
from check_twin_proof import ROOT,json,Path,tempfile,subprocess,verify_files,cover,inspect,restrict,targets
from check_residual import verify_case
from remaining import groups

def restricted(rows,tree,path):
    need=24
    for b in path:
        if 'single' in tree:
            j,v=tree['single']
            assert v==int(b)
            inspect(rows,j)
            tree=tree['child']
            need-=1
        else:
            j=tree['variable']
            assert cover(rows,j,True)
            tree=tree['children'][int(b)]
            need-=2
        rows=restrict(rows,j)[int(b)]
    assert len(rows)==64
    words=tuple(sorted(min(x,x^((1<<64)-1)) for x in
                (sum(int(v)<<i for i,v in enumerate(c)) for c in targets(rows))))
    return rows,words,need

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    labels=(ROOT.parent/'models/dyck/oracle16.txt').read_text().splitlines()
    assert len(labels)==32768 and all(len(r)==15 and set(r)<=set('FPT') for r in labels)
    rows=[[c==t for c in r for t in 'PT'] for r in labels]
    tree=json.loads((ROOT/'cover44.json').read_text())
    passed=[]
    with tempfile.TemporaryDirectory() as d:
        base=Path(d)
        subprocess.run(['gcc','-O2',ROOT.parent/'exact8/checker/drat-trim.c','-o',base/'check'],check=True)
        for (t,need),paths in groups().items():
            for path in paths:
                local,words,k=restricted(rows,tree,path)
                assert (words,k)==(t,need)
            folder=ROOT/'remaining'/paths[0]
            for k in range(need):
                record=json.loads((folder/f'k{k}.json').read_text())
                if record['status']=='SAT':
                    print('counterexample',paths,verify_case(local,record,need,base))
                    break
                if record['status']=='UNKNOWN':
                    print('unresolved',paths,k)
                    break
                assert record['status']=='UNSAT'
            else:
                passed.extend(paths)
                k=need
            verify_files(t,folder,k,base)
    print('certified',len(passed),passed)
