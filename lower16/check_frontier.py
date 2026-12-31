"""Graft verified improvements back into the original 44-gate proof."""
import json,tempfile
from replay import ROOT,verified
from pathlib import Path

def graft(node,path,need):
    if len(path)==9:
        r=cases.pop(path)
        assert r['need']==need
        if r['proof']:
            improved.append(path)
            return r['proof']
        return node
    if 'single' in node:
        j,b=node['single']
        return dict(single=[j,b],child=graft(node['child'],path+str(b),need-1))
    return dict(variable=node['variable'],children=[
        graft(c,path+str(b),need-2) for b,c in enumerate(node['children'])])

def cost(node):
    if 'cost' in node:return node['cost']
    if 'single' in node:return 1+cost(node['child'])
    return 2+min(map(cost,node['children']))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    data=json.loads((ROOT/'frontier.json').read_text())
    cases={r['path']:r for r in data}
    assert len(data)==len(cases)
    improved=[]
    tree=graft(json.loads((ROOT/'cover44.json').read_text()),'',24)
    assert not cases and all(cost(r['proof'])>=r['need'] for r in data if r['proof'])
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'tree.json'
        p.write_text(json.dumps(tree))
        print(len(improved),len(data),verified(p,strong='pin',five=True))
