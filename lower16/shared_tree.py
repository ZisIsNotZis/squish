"""Propagate local scores, and exhibit tight paths that block this fixed proof."""
from shared_five import check45,ROOT,json,subprocess,tempfile,Counter
from tight import replay
from verify_lower import restrict,targets
import sys

def visit(rows,node,path='',paid=0):
    if path is not None and path in check45.overrides:
        return visit(rows,check45.overrides[path],None,paid)
    if 'children' in node:
        return 2+min(visit(sub,c,None if path is None else path+str(b),paid+2)
                     for b,(sub,c) in enumerate(zip(restrict(rows,node['variable']),node['children'],strict=True)))
    if 'single' in node:
        j,b=node['single']
        return 1+visit(restrict(rows,j)[b],node['child'],None if path is None else path+str(b),paid+1)
    if 'folder' in node:return node['cost']
    extra=node.get('path',[])
    for j,b in extra:rows=restrict(rows,j)[b]
    rows=rows*(32//len(rows))
    t=tuple(sorted(min(x,x^0xffffffff) for x in
                   (sum(int(v)<<i for i,v in enumerate(c)) for c in targets(rows))))
    r=results[t]
    cost=max(node['cost'],r['adaptive'] if r['adaptive']>max(r['baseline'],r['previous']) else 0)
    totals[paid+len(extra)+cost]+=1
    if all(x>>16==x%65536 for x in t) and paid+len(extra)+cost==24:
        tight.add((tuple(x%65536 for x in t),cost))
    return cost+len(extra)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    results={tuple(r['goals']):r for r in check45.read('shared_five')}
    check45.sat,check45.small,check45.overrides={},set(),{}
    assert check45.proof('3120','302')==(21,24)
    totals=Counter()
    tight=set()
    labels=(ROOT.parent/'models/dyck/oracle16.txt').read_text().splitlines()
    rows=[[c==t for c in r for t in 'PT'] for r in labels]
    print(visit(rows,check45.read('cover44')),totals)
    file=ROOT/'shared_tight.json'
    if '--generate' in sys.argv:
        with tempfile.TemporaryDirectory() as d:
            exe=d+'/closure'
            subprocess.run(['g++','-O3','-std=c++17',ROOT/'closure.cpp','-o',exe],check=True)
            request=''.join(' '.join(map(str,[k,len(t),*t]))+'\n' for t,k in sorted(tight))
            lines=subprocess.check_output([exe,'--witness'],input=request,text=True).splitlines()
            file.write_text(json.dumps([list(map(int,line.split()[1:])) for line in lines])+'\n')
    count=0
    for (t,k),w in zip(sorted(tight),json.loads(file.read_text()),strict=True):
        if not w:continue
        assert len(w)==k
        replay(set(t),w)
        count+=1
    print('tight witnesses',count,len(tight))
    assert count>0
