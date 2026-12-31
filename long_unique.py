"""Run full structural interning and replay a per-gate proof for every length."""
from pathlib import Path
import subprocess,json,os,time,hashlib,sys
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

src=Path(os.environ.get('SQUISH_FLAT_DIR','_private/spatial/flat'))
out=Path(os.environ.get('SQUISH_UNIQUE_DIR','_private/spatial/unique'))
out.mkdir(exist_ok=True,parents=True)
exe=out/'intern'
subprocess.run(['g++','-O3','-std=c++17','long_unique.cpp','-o',exe],check=True)
rows=[]
for n in (list(map(int,sys.argv[1:])) if sys.argv[1:] else [2**k for k in range(3,15)]):
    start=time.monotonic()
    a,b,p=src/f'{n}.aig',out/f'{n}.aig',out/'mapping.bin'
    before,after,depth=map(int,subprocess.check_output([exe,a,b,p,'intern']).split())
    subprocess.run([exe,a,b,p,'check'],check=True)
    rows.append(dict(tokens=n,before=before,after=after,depth=depth,saved=before-after,
                     original=digest(a),result=digest(b),mapping=digest(p),all_edges_checked=True,
                     seconds=round(time.monotonic()-start,3)))
    print(n,before,after,before-after,depth,flush=True)
    p.unlink()
if not sys.argv[1:]:
    Path('results/long/unique.json').write_text(json.dumps(rows,indent=2)+'\n')
