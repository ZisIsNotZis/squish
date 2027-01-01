"""Change the ninth double elimination at each exact obstruction."""
import json,subprocess,tempfile
from concurrent.futures import ThreadPoolExecutor
from frontier import ROOT,load,split
from functools import lru_cache

@lru_cache(None)
def impossible(t):
    request=' '.join(map(str,[4,len(t),*t]))+'\n'
    return subprocess.check_output([exe],input=request,text=True)=='0\n'

def six(t):
    opts=[]
    for j in range(6):
        sub,forced,_,_=split(6,t,j,cofactor='pin')
        if forced:
            for b,x in enumerate(sub):opts.append((-len(x),j,b,x))
    for _,j,b,x in sorted(opts):
        if impossible(x):return dict(single=[j,b],child=dict(cost=5))

def parent(path):
    node=tree
    t=initial
    for n,b in enumerate(path):
        t=split(15-n,t,node['variable'])[0][int(b)]
        node=node['children'][int(b)]
    for j in range(7):
        if j==node['variable']:continue
        sub,_,two,_=split(7,t,j,cofactor='pin')
        if not two:continue
        a=six(sub[0])
        if a:
            b=six(sub[1])
            if b:return path,dict(variable=j,children=[a,b])
    return path,None

if __name__=='__main__':
    tree=json.loads((ROOT/'cover44.json').read_text())
    initial=load(15)
    paths=sorted({p[:-1] for p,r in json.loads((ROOT/'residual.json').read_text()).items() if r['status']=='SAT'})
    with tempfile.TemporaryDirectory() as d:
        exe=d+'/fast'
        subprocess.run(['g++','-O3','-std=c++17',ROOT/'fast.cpp','-o',exe],check=True)
        with ThreadPoolExecutor(6) as pool:result=dict(pool.map(parent,paths))
    print(len(result),sum(bool(p) for p in result.values()),impossible.cache_info())
    (ROOT/'reroute.json').write_text(json.dumps(result,indent=1)+'\n')
