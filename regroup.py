"""Generate zero-extra-cost divisors by regrouping a fanout-free conjunction."""
from collections import Counter, defaultdict
from itertools import combinations
import json, tempfile
from pathlib import Path
from aig import Graph, sweep, read, verify, tables
from resub.run import oracle


def options(g,outs):
    n = len(g.inputs)
    mask,inputs = tables(n)
    vals = [0,*inputs]
    users = defaultdict(set)
    use = Counter(o//2 for o in outs)
    gates = dict(enumerate(g.nodes,n+1))
    def value(t):
        return vals[t//2]^(mask if t&1 else 0)
    for j,(a,b) in gates.items():
        vals.append(value(a)&value(b))
        for t in (a,b):
            users[t//2].add(j)
            use[t//2] += 1
    def flatten(t):
        if t&1 or t//2<=n or use[t//2]>1:
            return [t]
        a,b = gates[t//2]
        return flatten(a)+flatten(b)
    choices = []
    for j,(a,b) in gates.items():
        leaves = flatten(a)+flatten(b)
        if len(leaves)<3:
            continue
        for u,v in combinations(range(len(leaves)),2):
            pair = (leaves[u],leaves[v])
            rest = [x for i,x in enumerate(leaves) if i not in (u,v)]
            choices.append((j,pair,rest,value(pair[0])&value(pair[1])))
    for root in gates:
        todo = [root]
        change = {root}
        for j in todo:
            for k in users[j]-change:
                todo.append(k)
                change.add(k)
        flipped = {root:vals[root]^mask}
        def get(t):
            return flipped.get(t//2,vals[t//2])^(mask if t&1 else 0)
        for k in sorted(change-{root}):
            a,b = gates[k]
            flipped[k] = get(a)&get(b)
        care = 0
        for t in outs:
            care |= get(t)^value(t)
        for j,pair,rest,word in choices:
            if j==root or any(t//2 in change for t in pair):
                continue
            diff = (word^vals[root])&care
            if diff==0 or diff==care:
                yield dict(root=root,host=j,pair=pair,rest=rest,inv=int(diff!=0),care=care.bit_count())


def rebuild(g,outs,opt):
    h = Graph(len(g.inputs))
    memo = dict(enumerate([0,*h.inputs]))
    def wire(t):
        i = t//2
        if i not in memo:
            if i in (opt['root'],opt['host']):
                v = h.and_(*map(wire,opt['pair']))
                if i==opt['host']:
                    for x in opt['rest']:
                        v = h.and_(v,wire(x))
                else:
                    v ^= opt['inv']
            else:
                v = h.and_(*map(wire,g.nodes[i-len(g.inputs)-1]))
            memo[i] = v
        return memo[i]^(t&1)
    return sweep(h,list(map(wire,outs)))


def run(name):
    src = Path('results/dyck16')/(name+'.aag')
    root = Path('results/regroup')/name
    root.mkdir(exist_ok=True,parents=True)
    ref = oracle(15)
    report = []
    with tempfile.TemporaryDirectory() as tmp:
        for step in range(64):
            g,outs = read(src)
            best = (len(g.nodes),0)
            hits = []
            for opt in options(g,outs):
                h,y = rebuild(g,outs,opt)
                if len(h.nodes)>=len(g.nodes):
                    continue
                dst = Path(tmp)/'test.aag'
                h.write(dst,y)
                check = verify(dst,15,ref)
                if check['mismatches']:
                    raise ValueError(opt)
                hits.append(dict(**opt,**check))
                if (check['ands'],check['depth'])<best:
                    best = check['ands'],check['depth']
                    h.write(root/f'{step}.aag',y)
            report.append(dict(source=str(src),ands=len(g.nodes),hits=hits))
            if not hits:
                break
            src = root/f'{step}.aag'
    (root/'report.json').write_text(json.dumps(report,indent=2))
    print(name,[(r['ands'],len(r['hits'])) for r in report])


if __name__=='__main__':
    for name in ('unordered','refined'):
        run(name)
