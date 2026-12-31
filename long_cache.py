"""Vary cache capacity and explicit control sharing. Audit all 39 feature rows."""
import tempfile,subprocess,os,json,hashlib,filecmp
from pathlib import Path
from array import array
import long_scale as base

def trial(n,cap,work,reference):
    share = cap == 'shared'
    limit = 120000 if share else cap
    tags=bytearray()
    def tagged(g,*args):
        start=len(g.nodes)//2
        out=base.step(g,*args)
        tags.extend(bytes(start-len(tags)))
        tags.extend(b'\1'*(len(g.nodes)//2-start))
        return out
    run,scope,_,_=base.load()
    g,h=base.compile_front(n,run,scope,limit=limit,share_controls=share,transition=tagged)
    m=len(g.nodes)//2
    tags.extend(bytes(m-len(tags)))
    features=array('I')
    keys=hashlib.sha256()
    for name,seq in h.items():
        keys.update(name.encode())
        for row in seq:
            keys.update(repr(sorted(row)).encode())
            features.extend(row[k] for k in sorted(row))
    del h
    if cap==120000:
        src=Path(os.environ.get('SQUISH_SCALE_DIR','_private/spatial/scale'))/f'{n}-best.net'
        with src.open('rb') as f:
            hdr=array('I');hdr.fromfile(f,2)
            assert list(hdr)==[n-1,m]
            data=array('I');data.fromfile(f,2*m)
            assert data==g.nodes
            del data
    with (work/'in').open('wb') as f:
        array('I',[n-1,m,len(features)]).tofile(f)
        f.write(tags)
        g.nodes.tofile(f);features.tofile(f)
    del g
    with (work/'in').open('rb') as src,(work/'out').open('wb') as dst:
        result=subprocess.run([work/'count'],stdin=src,stdout=dst,stderr=subprocess.PIPE,check=True)
    canonical,other,step,dup_other,dup_step=map(int,result.stderr.split())
    assert canonical+dup_other+dup_step==m==other+step
    with (work/'out').open('rb') as f:
        sha=hashlib.file_digest(f,'sha256').hexdigest()
    signature=(canonical,keys.hexdigest(),sha)
    if reference is None:
        (work/'out').replace(work/'baseline')
    else:
        assert signature==reference,(signature,reference)
        assert filecmp.cmp(work/'out',work/'baseline',shallow=False)
    return dict(n=n,cap=cap,front=m,step=step,duplicate_step=dup_step,duplicate_other=dup_other,
                canonical=canonical,features=len(features),key_hash=signature[1],canonical_hash=sha),signature

if __name__=='__main__':
    rows=[]
    with tempfile.TemporaryDirectory() as d:
        work=Path(d)
        subprocess.run(['g++','-O3','-std=c++17','long_cache.cpp','-o',work/'count'],check=True)
        for n in [128,256,512,1024,16384]:
            ref=None
            for cap in ([120000,'shared'] if n==16384 else [60000,120000,240000,10000000,'shared']):
                row,ref=trial(n,cap,work,ref)
                rows.append(row)
                print(n,cap,row['front'],row['duplicate_step'],row['duplicate_other'],flush=True)
    Path('results/long/cache.json').write_text(json.dumps(rows,indent=2)+'\n')
