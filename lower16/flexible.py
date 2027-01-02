"""Rebuild unresolved subtrees, optionally moving the single restriction earlier."""
from frontier import ROOT,load,split
from functools import lru_cache
from concurrent.futures import ThreadPoolExecutor
import json,tempfile,subprocess

@lru_cache(None)
def leaf(t,need):
    req=' '.join(map(str,[need-1,len(t),*t]))+'\n'
    ans=subprocess.check_output([exe],input=req,text=True)
    assert ans in ('0\n','1\n')
    return ans=='0\n'

@lru_cache(None)
def solve(t,n,wide):
    # At n=6 a 2+4 proof uses two cheap leaves, a 1+5 proof only one.
    singles=[]
    pairs=[]
    for j in range(n):
        sub,forced,two,_=split(n,t,j,cofactor='pin')
        if two:pairs.append((min(map(len,sub)),j,sub))
        if n==6 and forced and wide:
            singles.extend((len(x),j,b,x) for b,x in enumerate(sub))
    for _,j,sub in sorted(pairs,reverse=True):
        children=[]
        for x in sub:
            proof=(dict(cost=4) if leaf(x,4) else None) if n==6 else solve(x,n-1,False)
            if not proof:break
            children.append(proof)
        if len(children)==2:return dict(variable=j,children=children)
    if wide:
        for _,j,b,x in sorted(singles,reverse=True):
            if leaf(x,5):return dict(single=[j,b],child=dict(cost=5))
        if n>6:
            for _,j,sub in sorted(pairs,reverse=True):
                children=[]
                for x in sub:
                    proof=solve(x,n-1,False) or solve(x,n-1,True)
                    if not proof:break
                    children.append(proof)
                if len(children)==2:return dict(variable=j,children=children)

@lru_cache(None)
def forced_pairs(t,n):
    if n==5:return dict(cost=5) if leaf(t,5) else None
    opts=[]
    for j in range(n):
        sub,_,two,_=split(n,t,j,cofactor='pin')
        if two:opts.append((min(map(len,sub)),j,sub))
    for _,j,sub in sorted(opts,reverse=True):
        a=forced_pairs(sub[0],n-1)
        if a:
            b=forced_pairs(sub[1],n-1)
            if b:return dict(variable=j,children=[a,b])

@lru_cache(None)
def flexible(t,n):
    cached=solve(t,n,False) or solve(t,n,True)
    if cached:return cached
    if n==6:return
    singles=[]
    for j in reversed(range(n)):
        sub,forced,two,_=split(n,t,j,cofactor='pin')
        if two:
            a=flexible(sub[0],n-1)
            if a:
                b=flexible(sub[1],n-1)
                if b:return dict(variable=j,children=[a,b])
        if forced:singles.extend((len(x),j,b,x) for b,x in enumerate(sub))
    for _,j,b,x in sorted(singles,reverse=True):
        result=forced_pairs(x,n-1)
        if result:return dict(single=[j,b],child=result)

def repair(path):
    t,node=initial,tree
    for i,b in enumerate(path):
        t=split(15-i,t,node['variable'])[0][int(b)]
        node=node['children'][int(b)]
    n=15-len(path)
    if baseline:return path,solve(t,n,False) or solve(t,n,True)
    return path,flexible(t,n)

if __name__=='__main__':
    initial=load(15)
    tree=json.loads((ROOT/'cover44.json').read_text())
    import sys
    baseline=sys.argv[1]=='repair'
    depth=7 if baseline else int(sys.argv[1])
    if baseline:
        prev=json.loads((ROOT/'residual.json').read_text())
        paths=sorted({p[:7] for p in prev})
    else:
        assert depth in (5,6,7)
        prev=json.loads((ROOT/('repair.json' if depth==7 else f'flex{depth+1}.json')).read_text())
        paths=sorted({p[:depth] for p,r in prev.items() if not r})
    if len(sys.argv)>2:
        assert depth==5 and set(sys.argv[2:])<=set(paths)
        paths=sorted(set(sys.argv[2:]))
    with tempfile.TemporaryDirectory() as d:
        exe=d+'/fast'
        subprocess.run(['g++','-O3','-std=c++17',ROOT/'fast.cpp','-o',exe],check=True)
        with ThreadPoolExecutor(8) as pool:result=dict(pool.map(repair,paths))
    print(len(result),[p for p,v in result.items() if not v],leaf.cache_info())
    (ROOT/('repair.json' if baseline else f'flex{depth}.json' if len(sys.argv)==2 else 'flex5_'+ '_'.join(paths)+'.json')).write_text(json.dumps(result,separators=(',',':'))+'\n')
