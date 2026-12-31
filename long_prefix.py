"""Substitute certified causal prefixes, never cutting a later output's dependency."""
from pathlib import Path
import subprocess,json,hashlib,os
from synthesis.abc_optimize import aag_to_aig
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
base=Path('results/long')
src=Path(os.getenv('SQUISH_UNIQUE_DIR','_private/spatial/unique'))
out=Path(os.getenv('SQUISH_PREFIX_DIR','_private/spatial/prefix'))
out.mkdir(exist_ok=True,parents=True)
exe=out/'replace'
subprocess.run(['g++','-O3','-std=c++17','long_prefix.cpp','-o',exe],check=True)
pre=Path('results/dyck16/regroup.aag')
assert digest(pre)==json.loads((pre.parent/'certificate.json').read_text())['stages']['regroup']['sha256']
aag_to_aig(pre,out/'16.aig')
entries={r['tokens']:r for r in json.loads((base/'global/summary.json').read_text())}
rows=[]
for row in json.loads((base/'unique.json').read_text()):
    n=row['tokens']
    if n<=16:continue
    x=src/f'{n}.aig'
    assert digest(x)==row['result']
    if n in entries:
        q=entries[n]
        assert q['equivalent'] and q['source']==row['result']
        x=base/'global'/x.name
        assert digest(x)==q['result']
    short=16 if n<=64 else 64
    p,y=out/f'{short}.aig',out/f'{n}.aig'
    before,after,depth=map(int,subprocess.check_output([exe,x,p,y]).split())
    rows.append(dict(tokens=n,substituted=short,source=digest(x),prefix=digest(p),result=digest(y),
                     before=before,after=after,depth=depth))
    print(n,before,after,depth,flush=True)
(base/'prefix.json').write_text(json.dumps(rows,indent=2)+'\n')
