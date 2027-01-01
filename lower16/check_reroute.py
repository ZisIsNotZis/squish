"""Verify changed ninth restrictions and independently enumerate each distinct leaf."""
from check_upgrade import ROOT,replay,restrict,cover,obligations,json,tempfile,Path,subprocess,ThreadPoolExecutor

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    tree=json.loads((ROOT/'cover44.json').read_text())
    labels=(ROOT.parent/'models/dyck/oracle16.txt').read_text().splitlines()
    rows=[[c==t for c in r for t in 'PT'] for r in labels]
    routes=json.loads((ROOT/'reroute.json').read_text())
    assert set(routes)=={p[:-1] for p,r in json.loads((ROOT/'residual.json').read_text()).items() if r['status']=='SAT'}
    pending=set()
    for path,node in routes.items():
        if not node:continue
        local,k=replay(path,tree,rows)
        j=node['variable']
        assert k==8 and cover(local,j,True)
        for branch,child in zip(restrict(local,j),node['children'],strict=True):
            pending.update(obligations(branch,k-2,child))
    with tempfile.TemporaryDirectory() as d:
        exe=Path(d)/'five'
        subprocess.run(['g++','-O3','-std=c++17',ROOT/'five_check.cpp','-o',exe],check=True)
        def exclude(case):
            assert subprocess.check_output([exe],input=case,text=True)=='0\n'
        with ThreadPoolExecutor(8) as pool:list(pool.map(exclude,sorted(pending)))
    print(len(pending),[p for p,r in routes.items() if not r])
