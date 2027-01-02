"""Independently verify replacement subtrees from the original label rows."""
import json,tempfile,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
from check_residual import replay,ROOT,restrict,targets,inspect,Path
from replay import cover

def visit(rows,node):
    if 'single' in node:
        j,b=node['single']
        assert b in (0,1)
        inspect(rows,j)
        return 1+visit(restrict(rows,j)[b],node['child'])
    if 'children' in node:
        j=node['variable']
        assert cover(rows,j,True)
        return 2+min(visit(a,c) for a,c in zip(restrict(rows,j),node['children'],strict=True))
    assert len(rows)==32 and node['cost'] in (4,5)
    words=sorted(min(x,x^0xffffffff) for x in
                 (sum(int(v)<<i for i,v in enumerate(col)) for col in targets(rows)))
    obligations.add(' '.join(map(str,[node['cost']-1,len(words),*words]))+'\n')
    return node['cost']

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    labels=(ROOT.parent/'models/dyck/oracle16.txt').read_text().splitlines()
    rows=[[c==t for c in r for t in 'PT'] for r in labels]
    tree=json.loads((ROOT/'cover44.json').read_text())
    obligations=set()
    remaining=json.loads((ROOT/"residual.json").read_text())
    for name in sys.argv[1:] or ['repair']:
        data=json.loads((ROOT/(name+'.json')).read_text())
        for path,node in data.items():
            if not node:continue
            local,need=replay(path,tree,rows)
            assert visit(local,node)>=need
        prefixes=tuple(p for p,v in data.items() if v)
        remaining={p:r for p,r in remaining.items() if not p.startswith(prefixes)}
        print(name,len(data),sum(map(bool,data.values())), 'remaining',len(remaining),flush=True)
    def verify(line):
        assert subprocess.check_output([exe],input=line,text=True)=='0\n'
    with tempfile.TemporaryDirectory() as d:
        exe=Path(d)/'check'
        subprocess.run(['g++','-O3','-std=c++17',ROOT/'five_check.cpp','-o',exe],check=True)
        with ThreadPoolExecutor(8) as pool:list(pool.map(verify,sorted(obligations,reverse=True)))
    print('verified',len(obligations))
    print('uncovered', {p:r['status'] for p,r in remaining.items()})
