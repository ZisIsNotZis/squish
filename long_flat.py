"""Flatten packed periodic Dyck nets into globally shared binary AIGER."""
from __future__ import annotations
import hashlib, json, os, re, subprocess, sys, time
from array import array
import struct
from pathlib import Path

SIZES = [8,16,32,64,128,256,512,1024,2048,4096,8192,16384]
SRC = Path(os.environ.get('SQUISH_SCALE_DIR', '_private/spatial/scale'))
DST = Path(os.environ.get('SQUISH_FLAT_DIR', '_private/spatial/flat'))
REPORT = Path('results/long/flat.json')
HASH_SLOTS = 1 << 23


def sha(path: Path) -> str:
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(4*1024*1024),b''): h.update(b)
    return h.hexdigest()


def read_varint(f):
    x=0; shift=0
    while True:
        raw=f.read(1)
        if not raw: raise ValueError('truncated AIGER varint')
        b=raw[0]; x|=(b&127)<<shift
        if not b&128: return x
        shift+=7
        if shift>35: raise ValueError('invalid AIGER varint')


def check_packed(aig: Path, bits: Path, net: Path):
    """Evaluate the exported AIG on the source's 64 packed input lanes."""
    with net.open('rb') as nf:
        ni,front=struct.unpack('<II',nf.read(8))
        nf.seek(8+8*front)
        input_data=nf.read(8*ni)
    if len(input_data)!=8*ni: raise ValueError('packed input vector count mismatch')
    inputs=array('Q'); inputs.frombytes(input_data)
    expected=array('Q'); expected.frombytes(bits.read_bytes())
    if sys.byteorder!='little':
        inputs.byteswap(); expected.byteswap()
    with aig.open('rb') as f:
        header=f.readline().decode('ascii').split()
        if header[0]!='aig' or len(header)!=6: raise ValueError('bad binary AIGER header')
        M,I,L,O,A=map(int,header[1:])
        if L or I!=ni: raise ValueError('AIGER interface mismatch')
        outs=[int(f.readline()) for _ in range(O)]
        if len(expected)!=O: raise ValueError('packed fixture output count mismatch')
        vals=array('Q',[0]); vals.extend(inputs)
        mask=(1<<64)-1
        for z in range(A):
            d0=read_varint(f); d1=read_varint(f)
            lhs=2*(I+z+1); a=lhs-d0; b=a-d1
            if a>=lhs or b>a: raise ValueError('non-topological binary gate')
            va=vals[a>>1] ^ (mask if a&1 else 0)
            vb=vals[b>>1] ^ (mask if b&1 else 0)
            vals.append(va&vb)
        if f.read(1): raise ValueError('trailing AIGER data')
    for j,y in enumerate(outs):
        got=vals[y>>1] ^ (mask if y&1 else 0)
        if got!=expected[j]: raise ValueError(f'packed prediction mismatch at output {j}')
    return {'inputs':I,'outputs':O,'ands':A,'packed_lanes':64,'mismatches':0}


def run():
    DST.mkdir(parents=True,exist_ok=True); REPORT.parent.mkdir(parents=True,exist_ok=True)
    exe=Path('/tmp/long_flat')
    subprocess.run(['c++','-O3','-std=c++17','long_flat.cpp','-o',str(exe)],check=True)
    report={'algorithm':{'name':'spatial flatten + exact structural hashing + dead cone sweep',
      'literal':'uint32 AIGER literal; complement is xor 1; false=0; true=1',
      'simplifications':['AND false -> false','AND true -> other','AND x x -> x','AND x !x -> false','commutative fanin ordering'],
      'hash':'direct mapped 2^23 slots; key=(max_literal<<32)|min_literal; slot=splitmix64(key)&(2^23-1); full 64-bit key comparison; replacement on collision only loses reuse',
      'slots':HASH_SLOTS,'input_order':'all source inputs in order; two outputs per position in source position order'},'sizes':[]}
    if REPORT.exists():
        previous=json.loads(REPORT.read_text())
        by_size={row['tokens']:row for row in previous.get('sizes',[])}
        if 'resource_limit' in previous:
            report['resource_limit']=previous['resource_limit']
    else:
        by_size={}
    sizes=[int(x) for x in sys.argv[1:]] if len(sys.argv)>1 else SIZES
    for n in sizes:
        src=SRC/f'{n}-best.net'; bits=SRC/f'{n}.bits'; out=DST/f'{n}.aig'
        if not src.exists() or not bits.exists(): raise FileNotFoundError(src if not src.exists() else bits)
        t=time.monotonic()
        with src.open('rb') as f:
            p=subprocess.run([str(exe),str(out)],stdin=f,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,check=True)
        line=p.stderr.decode().strip()
        metrics={k:int(v) for k,v in re.findall(r'(raw|global|live|hits|inserts|collisions|identities|constants|depth|outputs)=(\d+)',line)}
        cert=check_packed(out,bits,src)
        row={'tokens':n,'source':str(src),'source_sha256':sha(src),'output':str(out),'output_sha256':sha(out),
          'bytes':out.stat().st_size,'raw_gates':metrics['raw'],'global_gates_before_sweep':metrics['global'],
          'live_gates':metrics['live'],'raw_to_global_saved':metrics['raw']-metrics['global'],
          'global_to_sweep_removed':metrics['global']-metrics['live'],'hash_hits':metrics['hits'],
          'hash_inserts':metrics['inserts'],'hash_collisions':metrics['collisions'],
          'identity_rewrites':metrics['identities'],'constant_rewrites':metrics['constants'],
          'depth':metrics['depth'],'inputs':cert['inputs'],'outputs':metrics['outputs'],
          'packed_fixture_check':cert,'exporter_log':line,'seconds':round(time.monotonic()-t,3)}
        by_size[n]=row
        report['sizes']=[by_size[k] for k in sorted(by_size)]
        REPORT.write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps(row),flush=True)
    print(f'wrote {REPORT}')

if __name__=='__main__': run()
