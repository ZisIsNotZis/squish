"""Measure direct-output charging on the remaining original restrictions."""
import flexible as f
from flexible import ROOT,load,split,json,subprocess,tempfile,ThreadPoolExecutor,lru_cache
from frontier import prefixes

@lru_cache(None)
def prove(t,n,need):
    if need>2*(n-5)+5:return None
    if n==5:return dict(cost=need) if f.leaf(t,need) else None
    options=[]
    for j in range(n):
        sub,single,double,_=split(n,t,j,cofactor='unique')
        if double:
            a=prove(sub[0],n-1,need-2)
            if a:
                b=prove(sub[1],n-1,need-2)
                if b:return dict(variable=j,children=[a,b])
        options.extend((len(x),j,b,x) for b,x in enumerate(sub) if single[b])
    for _,j,b,x in sorted(options,reverse=True):
        a=prove(x,n-1,need-1)
        if a:return dict(single=[j,b],child=a)

def attempt(case):
    path,t,need=case
    return path,prove(t,15-len(path),need)

if __name__=='__main__':
    todo=set(json.loads((ROOT/'residual.json').read_text()))
    for name in ('repair','flex7','flex6','flex5'):
        for p,v in json.loads((ROOT/(name+'.json')).read_text()).items():
            if v:todo={x for x in todo if not x.startswith(p)}
    tree=json.loads((ROOT/'cover44.json').read_text())
    cases=[case for case in prefixes(load(15),15,24,tree,'') if case[0] in todo]
    assert len(cases)==len(todo)
    with tempfile.TemporaryDirectory() as d:
        f.exe=d+'/fast'
        subprocess.run(['g++','-O3','-std=c++17',ROOT/'fast.cpp','-o',f.exe],check=True)
        with ThreadPoolExecutor(8) as pool:
            result={}
            for depth in (9,8,7,6):
                batch={}
                for path in sorted(todo):
                    t,node,need=load(15),tree,24
                    for i,b in enumerate(path[:depth]):
                        if 'single' in node:
                            j,v=node['single']
                            assert v==int(b)
                            node=node['child']
                            need-=1
                        else:
                            j=node['variable']
                            node=node['children'][int(b)]
                            need-=2
                        t=split(15-i,t,j)[0][int(b)]
                    batch[path[:depth]]=(path[:depth],t,need)
                found=dict(pool.map(attempt,batch.values()))
                result.update(found)
                todo={p for p in todo if not found[p[:depth]]}
                print(depth,len(batch),[p for p,v in found.items() if v],len(todo))
    (ROOT/'unique.json').write_text(json.dumps(result,indent=1)+'\n')
