"""Independently replay all AAG lines using one byte per original prediction row."""
from check_root_pairs import inputs,mask,polar,targets,check45
import hashlib

def verify(path,banned,expected):
    lines=iter(path.read_text().splitlines())
    header=next(lines).split()
    assert header[0]=='aag'
    m,n,l,o,a=map(int,header[1:])
    assert (n,l,o,m)==(15,0,30,15+a)
    assert [int(next(lines)) for _ in range(n)]==list(range(2,32,2))
    outs=[int(next(lines)) for _ in range(o)]
    assert all(0<=x<=2*m+1 for x in outs)
    values=[0,*inputs(15)]
    depth=[0]*16
    def value(x):return values[x//2]^(mask(15) if x&1 else 0)
    found=set()
    for i in range(16,m+1):
        z,x,y=map(int,next(lines).split())
        assert z==2*i and 0<=x<z and 0<=y<z
        v=value(x)&value(y)
        values.append(v)
        depth.append(1+max(depth[x//2],depth[y//2]))
        h=polar(v,15)
        if h in banned:found.add(banned[h])
    assert [value(x) for x in outs]==expected
    print(path.name,a,max(depth[x//2] for x in outs),len(found))
    return found

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    root=check45.ROOT
    raw=root.parent/'models/dyck/oracle16.txt'
    assert hashlib.sha256(raw.read_bytes()).hexdigest()=='7ab04656adbb44939ed352a0cf41f8e22accbad1dc269f86eba5798a55f48098'
    rows=[[c==s for c in r for s in 'PT'] for r in raw.read_text().splitlines()]
    assert len(rows)==32768 and all(len(r)==30 for r in rows)
    expected=[int.from_bytes(bytes(c),'little') for c in zip(*rows)]
    wires=(*inputs(15),*sorted(polar(int.from_bytes(bytes(c),'little'),15) for c in targets(rows)))
    banned={}
    for idx,r in enumerate(check45.read('root_pairs')):
        if r['stop']:continue
        i,a,j,b=r['pin']
        h=(wires[i]^(a*mask(15)))&(wires[j]^(b*mask(15)))
        banned[polar(h,15)]=idx
    assert len(banned)==666
    assert verify(root.parent/'results/dyck16/front_38.aag',banned,expected)==set(check45.read('root_hits')['front_38'])
    assert not verify(root/'avoid.aag',banned,expected)
