"""Construct equivalent DAGs avoiding the root conditional exclusions."""
from pathlib import Path
from itertools import product
from multiprocessing import Pool
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from aig import Graph,read,sweep,tables

def setup():
    global mask,inputs,banned,expected,off,src,outs
    mask,inputs=tables(15)
    rows=(ROOT.parent/'models/dyck/oracle16.txt').read_text().splitlines()
    assert len(rows)==32768 and len(set(rows[1::2]))==1
    expected=[sum(int(c==s)<<i for i,c in enumerate(col)) for col in zip(*rows) for s in 'PT']
    off=[(x>>1)&1 for x in expected]
    polar=lambda x:min(x,x^mask)
    wires=inputs+sorted(set(map(polar,expected))-{0,*map(polar,inputs)})
    banned={}
    for idx,r in enumerate(json.loads((ROOT/'root_pairs.json').read_text())):
        if r['stop']:continue
        i,a,j,b=r['pin']
        x=(wires[i]^(a*mask))&(wires[j]^(b*mask))
        banned[polar(x)]=idx
    assert len(banned)==666
    src,outs=read(ROOT.parent/'results/dyck16/front_38.aag')

def measure(g,outputs):
    vals=[0,*inputs]
    depth=[0]*16
    hits=set()
    def value(x):return vals[x//2]^(mask if x&1 else 0)
    for a,b in g.nodes:
        z=value(a)&value(b)
        vals.append(z)
        depth.append(1+max(depth[a//2],depth[b//2]))
        h=min(z,z^mask)
        if h in banned:hits.add(banned[h])
    assert list(map(value,outputs))==expected
    return len(hits),len(g.nodes),max(depth[x//2] for x in outputs)

def rewrite(config):
    mode,*digits=config
    g=Graph(15)
    x=g.inputs[0]
    index=[0,*g.inputs]
    if mode:index[1]=0
    for j,d in enumerate(digits,1):
        if d:index[j+1]=g.and_(x^1,g.inputs[j]^(d-1))^(d-1)
    def get(a):return index[a//2]^(a&1)
    for a,b in src.nodes:index.append(g.and_(get(a),get(b)))
    outputs=[g.and_(get(o)^bit,x^1)^bit for o,bit in zip(outs,off,strict=True)]
    return sweep(g,outputs,functional=True)

def distribute(g,outputs):
    # For the lone forbidden signal in the selected 907-gate circuit,
    # replace c & ~(a & b) by (c & ~a) | (c & ~b).
    vals=[0,*inputs]
    def val(a):return vals[a//2]^(mask if a&1 else 0)
    bad=[]
    for a,b in g.nodes:
        z=val(a)&val(b)
        if min(z,z^mask) in banned:bad.append(len(vals))
        vals.append(z)
    k,=bad
    a,b=g.nodes[k-16]
    result=Graph(15)
    remap=[0,*result.inputs]
    def get(x):return remap[x//2]^(x&1)
    for x,y in g.nodes:
        if 2*k+1 in (x,y):
            c=get(y if x==2*k+1 else x)
            gate=result.or_(result.and_(c,get(a)^1),result.and_(c,get(b)^1))
        else:gate=result.and_(get(x),get(y))
        remap.append(gate)
    return sweep(result,list(map(get,outputs)),functional=True)

def evaluate(config):
    return measure(*rewrite(config)),config

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    setup()
    tests=[(m,)+(0,)*8+d for m in range(2) for d in product(range(3),repeat=6)]
    with Pool(8,initializer=setup) as p:results=sorted(p.map(evaluate,tests))
    print(results[0],min(results,key=lambda r:r[0][1]),sum(r[0][0]==0 for r in results))
    (ROOT/'avoid.json').write_text(json.dumps(results,separators=(',',':'))+'\n')
    stats,config=next(r for r in results if r[0][0]==1)
    g,out=distribute(*rewrite(config))
    print(stats,config,measure(g,out))
    assert not measure(g,out)[0]
    g.write(ROOT/'avoid.aag',out)
