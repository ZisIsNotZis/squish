"""Group the remaining proof obligations by exact six-input function."""
from frontier import ROOT,prefixes,load,split
import json

def groups():
    paths=set(json.loads((ROOT/'residual.json').read_text()))
    for name in ('repair','flex7','flex6','flex5','unique'):
        data=json.loads((ROOT/(name+'.json')).read_text())
        paths={p for p in paths if not p.startswith(tuple(q for q,r in data.items() if r))}
    paths={p for p in paths if not p.startswith(('00000101','10000101'))}
    tree=json.loads((ROOT/'cover44.json').read_text())
    tasks={}
    for path,t,need in prefixes(load(15),15,24,tree,''):
        if path in paths:tasks.setdefault((t,need),[]).append(path)
    assert sum(map(len,tasks.values()))==len(paths)==13
    return tasks
if __name__=='__main__':
    for (t,n),paths in groups().items():print(paths,n,len(t))
