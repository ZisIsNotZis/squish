"""Count new admissible decisions, independently of leaf search."""
from unique import ROOT,load,split,json
from collections import Counter

tree=json.loads((ROOT/'cover44.json').read_text())
initial=load(15)
def measure(paths):
    counts=Counter()
    for path in paths:
        node,t,need=tree,initial,24
        for i,b in enumerate(path):
            if 'single' in node:
                j,v=node['single']
                assert int(b)==v
                node=node['child']
                need-=1
            else:
                j=node['variable']
                node=node['children'][int(b)]
                need-=2
            t=split(15-i,t,j)[0][int(b)]
        n=15-len(path)
        counts['need'+str(need)]+=1
        for j in range(n):
            _,s,d,_=split(n,t,j,cofactor='pin')
            _,ss,dd,_=split(n,t,j,cofactor='unique')
            assert dd>=d and min(ss)>=s
            counts.update(pins=1,old_single=2*s,new_single=sum(ss)-2*s,
                          old_double=d,new_double=dd-d)
    return dict(counts)

if __name__=='__main__':
    results=json.loads((ROOT/'unique.json').read_text())
    for depth in (9,8,7,6):
        print(depth,measure(p for p in results if len(p)==depth))
