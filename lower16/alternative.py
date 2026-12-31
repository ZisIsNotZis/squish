from hybrid import *
import random
def attempt(t):
    n=10
    states={t:[]}
    rng=random.Random(33)
    while n>4:
        choices={}
        for state,path in states.items():
            for j in range(n):
                sub,forced,*_=split(n,state,j)
                if forced:
                    for b,child in enumerate(sub):
                        if len(child)>=3:
                            choices.setdefault(child,path+[[j,b]])
        n-=1
        pairs=list(choices.items())
        rng.shuffle(pairs)
        states=dict(pairs[:230] if n>4 else pairs)
    def hardness(t):
        left,l=rank(t,4)
        # Difficult outputs may need to be built with few other available targets.
        return (left==l,left-0.65*l)
    for state in sorted(states,key=hardness,reverse=True)[:15]:
        if test(state,4,3)=='UNSAT':
            return dict(path=states[state],remaining=4,hidden=4,targets=list(state))
def go(t,node):
    if 'children' in node:
        for b,ch in zip(split(node['variable']+1,t,node['variable'])[0],node['children']):go(b,ch)
    elif node['hidden']<4:
        v=attempt(t)
        if v:node.update(v)
        print(node['hidden'],flush=True)
t=load(15)
tree=json.loads((ROOT/'tree.json').read_text())
with tempfile.TemporaryDirectory() as w:
    prepare(w)
    go(t,tree)
    (ROOT/'stronger.json').write_text(json.dumps(tree,indent=1)+'\n')
