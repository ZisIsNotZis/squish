"""Choose an early one-sided restriction, then require double eliminations."""
import flexible as f
from flexible import ROOT,load,split,json,subprocess,tempfile,ThreadPoolExecutor

def attempt(task):
    path,j,b,t=task
    proof=f.forced_pairs(t,9)
    return path,dict(single=[j,b],child=proof) if proof else None

if __name__=='__main__':
    paths={p[:5] for p,r in json.loads((ROOT/'reroute.json').read_text()).items() if not r}
    tasks=[]
    for path in sorted(paths):
        t=load(15)
        node=json.loads((ROOT/'cover44.json').read_text())
        for i,b in enumerate(path):
            t=split(15-i,t,node['variable'])[0][int(b)]
            node=node['children'][int(b)]
        for j in range(10):
            subs,forced,_,_=split(10,t,j,cofactor='pin')
            if forced:
                tasks.extend((path,j,b,x) for b,x in enumerate(subs))
    result={p:[] for p in sorted(paths)}
    with tempfile.TemporaryDirectory() as d:
        f.exe=d+'/fast'
        subprocess.run(['g++','-std=c++17','-O3',ROOT/'fast.cpp','-o',f.exe],check=True)
        with ThreadPoolExecutor(8) as pool:
            for (_,j,b,_),(path,proof) in zip(tasks,pool.map(attempt,tasks),strict=True):
                result[path].append(dict(pin=j,value=b,proof=proof))
    print(len(tasks),{p:sum(bool(t["proof"]) for t in x) for p,x in result.items()},f.leaf.cache_info())
    (ROOT/'early_single.json').write_text(json.dumps(result,separators=(',',':'))+'\n')
