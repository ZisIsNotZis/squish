"""Can the certified tree survive exposing a first hidden gate at the root?"""
from shared_first import first,ROOT,json,Counter
from hidden import load,split,basis
from shared_tree import check45

def build(t,n,node,path=''):
    if path is not None and path in check45.overrides:
        return build(t,n,check45.overrides[path],None)
    if 'single' in node:
        j,b=node['single']
        children=[(b,node['child'])]
    elif 'children' in node:
        j=node['variable']
        children=list(enumerate(node['children']))
    elif node.get('path'):
        (j,b),*rest=node['path']
        children=[(b,dict(path=rest,cost=node['cost']))]
    else:return (t,n,None,[])
    sub=split(n,t,j)[0]
    return (t,n,j,[(b,build(sub[b],n-1,c,None if path is None else path+str(b))) for b,c in children])

def test(tree,h):
    t,n,j,children=tree
    if h is None or h in t:return 0
    if j is None:return n
    augmented=tuple(sorted((*t,h)))
    _,forced,double,_=split(n,augmented,j,cofactor='pin')
    if len(children)==2:
        if not double:return n
    elif not forced and not split(n,augmented,j,cofactor='unique')[1][children[0][0]]:
        return n
    sub=split(n,[h],j)[0]
    for b,c in children:
        stop=test(c,sub[b][0] if sub[b] else None)
        if stop:return stop
    return 0

def prepare():
    check45.sat,check45.small,check45.overrides={},set(),{}
    assert check45.proof('3120','302')==(21,24)
    t=load(15)
    return build(t,15,check45.read('cover44')),first(15,t)

if __name__=='__main__':
    tree,hs=prepare()
    results=[test(tree,h) for h in hs]
    print(len(results),Counter(results))
    (ROOT/'root_first.json').write_text(json.dumps(results)+'\n')
