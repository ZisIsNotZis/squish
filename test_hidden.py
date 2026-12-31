"""Exhaustive small sanity check against all output subsets of tiny AIGs."""
from itertools import combinations,product
from hidden import basis,normalize,adaptive
import json
from pathlib import Path


def audit(n,depth):
    mask,inputs,free=basis(n)
    states={frozenset()}
    tested=set()
    counts=[]
    for cost in range(depth+1):
        next_states=set()
        for nodes in states:
            for k in range(1,cost+1):
                for subset in combinations(sorted(nodes),k):
                    if subset not in tested:
                        h,_=adaptive(n,subset)
                        if len(subset)+h>cost:
                            raise ValueError((subset,cost,h))
                        tested.add(subset)
            if cost==depth:
                continue
            signals=list(inputs)+list(nodes)
            for a,b in combinations(signals,2):
                for ra,rb in product((0,mask),repeat=2):
                    y=(a^ra)&(b^rb)
                    v=min(y,y^mask)
                    if v not in free and v not in nodes:
                        next_states.add(nodes|{v})
        counts.append(len(states))
        states=next_states
    return dict(inputs=n,depth_limit=depth,sets_by_gate_count=counts,outputs_checked=len(tested))


if __name__=="__main__":
    data=[audit(2,4),audit(3,3)]
    print(data)
    Path("results/restriction-sanity.json").write_text(json.dumps(data,indent=2))
