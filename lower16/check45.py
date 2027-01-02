"""Replay the entire 45-gate restriction argument from the frozen labels."""
from check_twin_proof import ROOT,json,Path,tempfile,subprocess,verify_files,cover,inspect,restrict,targets
from check_repair import unique_single
from concurrent.futures import ThreadPoolExecutor
import sys

def read(name):
    return json.loads((ROOT/(name+'.json')).read_text())

def leaf(rows,folder,need):
    assert len(rows)==64
    t=tuple(sorted(min(x,x^((1<<64)-1)) for x in
             (sum(int(v)<<i for i,v in enumerate(c)) for c in targets(rows))))
    assert sat.setdefault(folder,(t,need))==(t,need)
    return need

def visit(rows,node,path=''):
    if path is not None:
        if path in overrides:
            return visit(rows,overrides[path],None)
        if len(path)==9:
            raise ValueError(('uncovered',path))
    if 'folder' in node:return leaf(rows,node['folder'],node['cost'])
    if 'single' in node:
        j,b=node['single']
        assert b in (0,1)
        try:inspect(rows,j)
        except ValueError:assert unique_single(rows,j,b)
        return 1+visit(restrict(rows,j)[b],node['child'],None if path is None else path+str(b))
    if 'children' in node:
        j=node['variable']
        assert len(node['children'])==2 and cover(rows,j,True)
        return 2+min(visit(sub,c,None if path is None else path+str(b))
                     for b,(sub,c) in enumerate(zip(restrict(rows,j),node['children'],strict=True)))
    for j,b in node.get('path',[]):
        assert b in (0,1)
        inspect(rows,j)
        rows=restrict(rows,j)[b]
    assert len(rows) in (8,16,32) and 2<=node['cost']<=5
    rows=rows*(32//len(rows))
    words=sorted(min(x,x^0xffffffff) for x in
                 (sum(int(v)<<i for i,v in enumerate(c)) for c in targets(rows)))
    small.add(' '.join(map(str,[node['cost']-1,len(words),*words]))+'\n')
    return node['cost']+len(node.get('path',[]))

def proof(single,other):
    overrides.update({r['path']:r['proof'] for r in read('frontier') if r['proof']})
    for name in ('upgrade','repair','flex7','flex6','flex5','unique'):
        overrides.update({p:v for p,v in read(name).items() if v})
    for p in ('00000101','10000101'):
        overrides[p]=dict(single=[2,0],child=dict(folder='twins/'+p,cost=7))
    for paths in (['000000010','010000010','010100010','100000010','100100010'],
                  ['000001001','100001001'],['011001010'],['100101010']):
        for p in paths:overrides[p]=dict(folder='remaining/'+paths[0],cost=7)
    j,b,k,v=map(int,single)
    assert other[:2]==str(j)+str(1-b)
    children=[None,None]
    children[b]=dict(single=[k,v],child=dict(folder='last/'+single,cost=7))
    children[1-b]=dict(variable=int(other[2]),children=[
        dict(folder='last/'+other+str(i),cost=6) for i in range(2)])
    for p in ('0001000','0010000','0110000','1010000'):
        overrides[p]=dict(variable=j,children=children)
    labels=(ROOT.parent/'models/dyck/oracle16.txt').read_text().splitlines()
    assert len(labels)==32768 and all(len(r)==15 and set(r)<=set('FPT') for r in labels)
    rows=[[c==t for c in r for t in 'PT'] for r in labels]
    return len(targets(rows)),visit(rows,read('cover44'))

def check_small(line):
    assert subprocess.check_output([checker],input=line,text=True)=='0\n'

def check_sat(item):
    folder,(t,need)=item
    with tempfile.TemporaryDirectory() as d:
        base=Path(d)
        (base/'check').symlink_to(drat)
        verify_files(t,ROOT/folder,need,base)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    sat,small,overrides={},set(),{}
    m,h=proof(*sys.argv[1:])
    assert (m,h)==(21,24)
    print('pending',len(small),len(sat),sum(n for t,n in sat.values()),flush=True)
    with tempfile.TemporaryDirectory() as d:
        checker=Path(d)/'five'
        drat=Path(d)/'drat'
        subprocess.run(['gcc','-O2',ROOT.parent/'exact8/checker/drat-trim.c','-o',drat],check=True)
        subprocess.run(['g++','-O3','-std=c++17',ROOT/'five_check.cpp','-o',checker],check=True)
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(check_small,sorted(small,reverse=True)))
        for item in sat.items():check_sat(item)
    print('verified',m,h,m+h)
