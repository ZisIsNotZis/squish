"""Independent row restriction and exhaustive <=2 helper verification."""
import json,sys
from pathlib import Path
from itertools import combinations
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from verify_lower import targets,restrict,inspect

def possible(rows, budget):
    mask=(1<<len(rows))-1
    def canon(x):return min(x,mask^x)
    def word(col):return canon(sum(int(bit)<<i for i,bit in enumerate(col)))
    goal={word(col) for col in targets(rows)}
    start={word((i>>j)&1 for i in range(len(rows))) for j in range(len(rows).bit_length()-1)}
    def dfs(known,k):
        while True:
            # Each target may be produced at zero hidden cost. Grow to
            # closure before branching on the next non-target AND.
            candidates=set()
            for x,y in combinations(known,2):
                for a in (x,x^mask):
                    for b in (y,y^mask):
                        candidates.add(canon(a&b))
            candidates.difference_update(known)
            candidates.discard(0)
            more=goal&candidates
            if not more:break
            known=known|more
        if known>=goal:return True
        return k>0 and any(dfs(known|{x},k-1) for x in candidates)
    return dfs(start,budget)

def check(rows,node):
    if 'children' in node:
        j=node['variable']
        assert len(node['children'])==2 and inspect(rows,j)
        return 2+min(check(child,p) for child,p in zip(restrict(rows,j),node['children']))
    for j,b in node['path']:
        assert b in (0,1)
        inspect(rows,j)
        rows=restrict(rows,j)[b]
    assert len(rows)==16
    assert not possible(rows,2)
    return len(node['path'])+3

def verified():
    if not __debug__:raise ValueError('requires assertions')
    labels=Path('models/dyck/oracle16.txt').read_text().splitlines()
    rows=[[c==d for c in row for d in 'PT'] for row in labels]
    assert len(rows)==32768 and all(len(r)==30 for r in rows)
    m=len(targets(rows))
    h=check(rows,json.loads(Path(__file__).with_name('tree.json').read_text()))
    return m,h,m+h

if __name__=="__main__": print(*verified())
