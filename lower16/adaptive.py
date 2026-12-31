"""Search proof trees with a variable depth of two-gate eliminations."""
import json,random,sys,tempfile
from functools import lru_cache
from hybrid import load,split,rank,test,prepare,ROOT

@lru_cache(None)
def finish(t,n,need):
    states={t:[]}
    rng=random.Random(318)
    while n>4:
        c={}
        for state,path in states.items():
            for j in range(n):
                bs,forced,*_=split(n,state,j)
                if forced:
                    for b,child in enumerate(bs):
                        if len(child)>=3:c.setdefault(child,path+[[j,b]])
        n-=1
        pairs=list(c.items())
        rng.shuffle(pairs)
        states=dict(pairs[:140] if n>4 else pairs)
    def hardness(t):
        missing,l=rank(t,4)
        return missing-0.7*l+0.2*sum(min(x.bit_count(),16-x.bit_count())>=5 for x in t)
    for small in sorted(states,key=hardness,reverse=True)[:12]:
        if test(small,4,need-1)=='UNSAT':
            return dict(path=states[small],cost=need)
    return None

@lru_cache(None)
def solve(n,t):
    # 15-n double eliminations followed by n-4 single eliminations.
    # Need at least (goal-21) - (30-2*n) - (n-4) residual helpers.
    need=goal+n-47
    if need==3:return finish(t,n,need)
    for j in range(n-1,-1,-1):
        sub,forced,two,_=split(n,t,j)
        if not two:continue
        a=solve(n-1,sub[0])
        if a is None:continue
        b=solve(n-1,sub[1])
        if b is not None:return dict(variable=j,children=[a,b])
    if n<=10:return finish(t,n,need)
    return None

if __name__=='__main__':
    goal=int(sys.argv[1]) if len(sys.argv)>1 else 41
    assert goal in (41,42)
    state=load(15)
    with tempfile.TemporaryDirectory() as d:
        prepare(d)
        proof=solve(15,state)
        print(bool(proof),solve.cache_info(),finish.cache_info(),test.cache_info())
        if proof:
            dst='adaptive.json' if goal==41 else 'deep.json'
            (ROOT/dst).write_text(json.dumps(proof,indent=1)+'\n')
