"""Recover every occurrence and immediate parent of the four-input tight leaves."""
from shared_tree import check45,ROOT,json,restrict,targets
from shared_first import first
from collections import defaultdict

def words(rows):
    mask=(1<<len(rows))-1
    return tuple(sorted(min(x,x^mask) for x in
                 (sum(int(v)<<i for i,v in enumerate(c)) for c in targets(rows))))

def collect():
    check45.sat,check45.small,check45.overrides={},set(),{}
    assert check45.proof('3120','302')==(21,24)
    labels=(ROOT.parent/'models/dyck/oracle16.txt').read_text().splitlines()
    cases=defaultdict(list)
    def walk(rows,node,path='',paid=0,trail=()):
        if path is not None and path in check45.overrides:
            return walk(rows,check45.overrides[path],None,paid,trail)
        if 'folder' in node:return
        if 'children' in node:
            j=node['variable']
            for b,(sub,c) in enumerate(zip(restrict(rows,j),node['children'],strict=True)):
                walk(sub,c,None if path is None else path+str(b),paid+2,trail+((j,b,2),))
        elif 'single' in node:
            j,b=node['single']
            walk(restrict(rows,j)[b],node['child'],None if path is None else path+str(b),paid+1,trail+((j,b,1),))
        elif node.get('path'):
            (j,b),*rest=node['path']
            walk(rows,dict(single=[j,b],child=dict(path=rest,cost=node['cost'])),None,paid,trail)
        elif len(rows)==16:
            original=full
            for j,b,_ in trail[:-1]:original=restrict(original,j)[b]
            assert len(original)==32 and paid+node['cost']==24
            cases[words(original),24-paid+trail[-1][2]].append((trail,words(rows)))
    full=[[c==t for c in r for t in 'PT'] for r in labels]
    walk(full,check45.read('cover44'))
    return cases

if __name__=='__main__':
    for (t,k),occ in collect().items():
        print(len(t),k,len(occ),len(first(5,t)),[item[0][-1] for item in occ])
