"""Force the sixth input closed. The remaining fifth-prefix state must expose height one."""
from pathlib import Path
from run import *
def main():
    n=5
    s.N=n
    s.MASK,s.X=tables(n)
    values=[x>>32 for x in prefix(6)]
    s.oracle=lambda:values
    out=ROOT/'closed'
    out.mkdir(exist_ok=True)
    s.ROOT=out
    with tempfile.TemporaryDirectory() as work,contextlib.chdir(work):
        drat=Path('_private/drat')
        drat.mkdir(parents=True)
        subprocess.run(['gcc','-O2',ROOT.parent/'exact8/checker/drat-trim.c','-o',drat/'check'],check=True)
        for k in range(8):
            s.solve(k,1200000,'cadical195',proof=True)
            r=json.loads((out/f'k{k}_cadical195_1200000_proof.json').read_text())
            if r['status']=='SAT':break
            if r['status']=='UNSAT':
                for ext in ('trim','cnf'):
                    f=drat/f'k{k}.{ext}'
                    (out/(f.name+'.gz')).write_bytes(gzip.compress(f.read_bytes(),mtime=0))
if __name__=='__main__':main()
