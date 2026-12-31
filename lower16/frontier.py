"""Measure where a one-gate upgrade of the fixed 44-gate tree fails."""
import json,subprocess,tempfile
from collections import Counter
import interleave as lift
import sys
from interleave import ROOT,load,split,solve

def prefixes(t,n,need,node,path):
    if n==6:
        yield path,t,need
    elif 'single' in node:
        j,b=node['single']
        yield from prefixes(split(n,t,j)[0][b],n-1,need-1,node['child'],path+str(b))
    else:
        j=node['variable']
        for b,x in enumerate(split(n,t,j)[0]):
            yield from prefixes(x,n-1,need-2,node['children'][b],path+str(b))

if __name__=='__main__':
    lift.extended=True
    lift.early='--late' not in sys.argv
    tree=json.loads((ROOT/'cover44.json').read_text())
    cases=list(prefixes(load(15),15,24,tree,''))
    with tempfile.TemporaryDirectory() as d:
        exe=d+'/fast'
        subprocess.run(['g++','-O3','-std=c++17',ROOT/'fast.cpp','-o',exe],check=True)
        with subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as lift.proc:
            try:
                lift.mode='pin'
                results=[]
                for path,t,need in cases:
                    proof=solve(t,6,need)
                    results.append(dict(path=path,need=need,targets=len(t),proof=proof))
            finally:lift.proc.stdin.close()
    print(Counter((r['need'],bool(r['proof'])) for r in results),solve.cache_info())
    (ROOT/('frontier.json' if lift.early else 'late.json')).write_text(json.dumps(results,separators=(',',':'))+'\n')
