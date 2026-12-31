"""Unrestricted cross-position ABC against the identically hashed whole DAG."""
import os,hashlib,json,subprocess,time,re,concurrent.futures
from pathlib import Path
from compare import LOCAL,ABC_DEFAULT
root=Path(os.environ.get('SQUISH_UNIQUE_DIR','_private/spatial/unique'))
dest=Path('results/long/global')
dest.mkdir(exist_ok=True,parents=True)

def trial(n):
    src=root/f'{n}.aig'
    dst=dest/f'{n}.aig'
    log=[]
    rec=dict(tokens=n,source=hashlib.sha256(src.read_bytes()).hexdigest())
    for label,script in [('build',f'read_aiger {src}; print_stats; {LOCAL}; print_stats; write_aiger -s {dst}'),
                         ('proof',f'cec {src} {dst}')]:
        start=time.monotonic()
        try:
            p=subprocess.run([ABC_DEFAULT,'-c',script],timeout=120,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            text=p.stdout.decode(errors='replace')
            assert p.returncode==0
        except subprocess.TimeoutExpired as e:
            text=(e.stdout or b'').decode(errors='replace')+'\nTIMEOUT\n'
        text=re.sub(r'\x1b\[[0-9;]*m','',text).replace(str(root),'<unique>')
        log.append(text)
        rec[label+'_seconds']=round(time.monotonic()-start,3)
        if label=='build':
            if not dst.exists():break
            rec['result']=hashlib.sha256(dst.read_bytes()).hexdigest()
            rec['ands']=int(dst.open('rb').readline().split()[-1])
        else:rec['equivalent']='Networks are equivalent' in text
    (dest/f'{n}.txt').write_text('\n'.join(log))
    return rec
with concurrent.futures.ThreadPoolExecutor(2) as ex:
    out=list(ex.map(trial,[32,64]))
print(out)
(dest/'summary.json').write_text(json.dumps(out,indent=2)+'\n')
