"""Count distinct certified exclusions in each frozen 16-token implementation."""
from root_first import ROOT,json,load,basis
from aig import read
import hashlib

def hits(path,record):
    assert hashlib.sha256(path.read_bytes()).hexdigest()==record['sha256']
    g,out=read(path)
    assert len(g.inputs)==15 and len(g.nodes)==record['ands']
    refs=[0]*(16+len(g.nodes))
    for a,b in g.nodes:
        refs[a>>1]+=1
        refs[b>>1]+=1
    for x in out:refs[x>>1]+=1
    v=[0,*inputs]
    found=set()
    def val(a):return v[a>>1]^(mask if a&1 else 0)
    for a,b in g.nodes:
        z=val(a)&val(b)
        v.append(z)
        h=min(z,z^mask)
        if h in banned:found.add(banned[h])
        for i in (a>>1,b>>1):
            refs[i]-=1
            if not refs[i]:v[i]=None
    assert [val(a) for a in out]==expected
    return sorted(found)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    mask,inputs,_=basis(15)
    wires=(*inputs,*load(15))
    banned={}
    for idx,r in enumerate(json.loads((ROOT/'root_pairs.json').read_text())):
        if r['stop']:continue
        i,a,j,b=r['pin']
        h=(wires[i]^(a*mask))&(wires[j]^(b*mask))
        banned[min(h,h^mask)]=idx
    assert len(banned)==666
    rows=(ROOT.parent/'models/dyck/oracle16.txt').read_text().splitlines()
    expected=[sum(int(c==s)<<i for i,c in enumerate(col)) for col in zip(*rows) for s in 'PT']
    base=ROOT.parent/'results/dyck16'
    stages=json.loads((base/'certificate.json').read_text())['stages']
    results={name:hits(base/(name+'.aag'),r) for name,r in stages.items()}
    print(len(results),min(map(len,results.values())),max(map(len,results.values())))
    print([(name,len(v)) for name,v in results.items() if name.startswith('front_')])
    (ROOT/'root_hits.json').write_text(json.dumps(results,separators=(',',':'))+'\n')
