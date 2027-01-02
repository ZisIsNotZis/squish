"""Reconstruct exact-cost paths using all rows and the original 45 tree."""
from leaf_ceiling import tasks,ROOT,json,Counter,Path,tempfile
from ancestors import words,check45,restrict
from aig import read

def replay(t,k,record,path):
    assert tuple(record['goals'])==t and record['hidden']==k
    if record['status']!='SAT':return False
    path.write_text(record['aag'])
    g,outputs=read(path)
    assert len(g.inputs)==5 and len(g.nodes)==len(t)+k and len(outputs)==len(t)
    for i in range(32):
        pins=[0]+[(i>>j)&1 for j in range(5)]
        def val(x):return pins[x>>1]^(x&1)
        for a,b in g.nodes:pins.append(val(a)&val(b))
        assert [val(x) for x in outputs]==[(x>>i)&1 for x in t]
    return True

def walk(rows,node,path='',paid=0,trace=()):
    if path is not None and path in check45.overrides:
        return walk(rows,check45.overrides[path],None,paid,trace)
    if 'folder' in node:return
    if 'children' in node:
        j=node['variable']
        for b,(sub,c) in enumerate(zip(restrict(rows,j),node['children'],strict=True)):
            walk(sub,c,None if path is None else path+str(b),paid+2,trace+((j,b),))
    elif 'single' in node:
        j,b=node['single']
        walk(restrict(rows,j)[b],node['child'],None if path is None else path+str(b),paid+1,trace+((j,b),))
    else:
        for j,b in node.get('path',[]):
            rows=restrict(rows,j)[b]
            paid+=1
            trace+=((j,b),)
        if len(rows)!=32:return
        t=words(rows)
        if (t,node['cost']) in exact and paid+node['cost']==24:
            tight.append(trace)
            reached.add(t)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    data=check45.read('leaf_ceiling')
    with tempfile.TemporaryDirectory() as d:
        exact={(t,k) for (t,k),r in zip(tasks(),data,strict=True)
               if replay(t,k,r,Path(d)/'leaf.aag')}
    reached=set()
    tight=[]
    labels=(ROOT.parent/'models/dyck/oracle16.txt').read_text().splitlines()
    walk([[c==t for c in r for t in 'PT'] for r in labels],check45.read('cover44'))
    print('verified',Counter(k for t,k in exact),'tight functions',len(reached),'paths',len(tight))
    print('distinct prefixes',[(i,len({p[:i] for p in tight})) for i in range(1,11)])
