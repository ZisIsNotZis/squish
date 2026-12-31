"""Check certificate bindings and exercise the shipped standalone AIGs."""
import lzma,hashlib,json,shutil,tempfile,subprocess,sys
from array import array
from pathlib import Path
from long_scale import vectors, distinct
from synthesis.abc_optimize import aag_to_aig
root=Path('results/long')

def read(name):return json.loads((root/(name+'.json')).read_text())
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def check():
    assert __debug__ and sys.byteorder=='little'
    flat=read('flat_check')
    assert flat['all_passed'] and flat['manifest_sha256']==digest(root/'flat.json')
    scale=read('scale')
    assert [x['tokens'] for x in scale]==[1<<k for k in range(3,15)]
    abc={r['tokens']:r for r in read('global/summary')}
    prefix={r['tokens']:r for r in read('prefix')}
    distant=read('distant')
    with tempfile.TemporaryDirectory() as d:
        d=Path(d)
        aag_to_aig(Path('results/dyck16/regroup.aag'),d/'16.aig')
        source16=digest(d/'16.aig')
        subprocess.run(['g++','-O3','-std=c++17','long_release.cpp','-o',d/'play'],check=True)
        for r,v,f,u in zip(scale,read('verified')['cases'],flat['sizes'],read('unique'),strict=True):
            n=r['tokens']
            assert n==v['n']==f['tokens']==u['tokens']
            assert r['sparse']['sha256']==v['proved_sparse']
            assert r['best']['sha256']==v['proved_best']==f['source_sha256']
            assert f['aig_sha256']==u['original'] and f['live_gates']==u['before']
            assert f['all_outputs_equal'] and u['all_edges_checked']
            if n<=16:continue
            src=u['result']
            if n in abc:
                a=abc[n]
                assert a['equivalent'] and src==a['source']
                src=a['result']
                assert digest(root/f'global/{n}.aig')==src
            p=prefix[n]
            assert src==p['source'] and p['prefix']==(source16 if n<=64 else prefix[64]['result'])
            if n not in (32,64,16384):continue
            dst=d/'net.aig'
            with lzma.open(root/f'{n}.aig.xz','rb') as z,dst.open('wb') as g:shutil.copyfileobj(z,g,1<<20)
            assert digest(dst)==p['result']
            with dst.open('rb') as g:
                assert list(map(int,g.readline().split()[1:]))==[p['after']+n-1,n-1,0,2*(n-1),p['after']]
            def play(xs):
                return subprocess.check_output([d/'play',dst],input=array('Q',xs).tobytes())
            outputs=play(vectors(n))
            assert hashlib.sha256(outputs).hexdigest()==r['best']['predictions']
            assert distinct(n,outputs)==r['distinct_lower']
            if n==16384:
                xs=distant['prefix']+[distant['fill']]*distant['repeat']+distant['suffix']
                packed=[3*x for x in xs]
                packed[distant['flip']]^=2
                bits=array('Q')
                bits.frombytes(play(packed))
                j=distant['changed_output']
                assert [sum(((bits[2*j+b]>>i)&1)<<b for b in (0,1)) for i in (0,1)]==distant['labels']
            print(n,p['after'],'verified',flush=True)

if __name__=='__main__':check()
