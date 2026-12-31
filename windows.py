"""Joint observable rewrites for two independent roots in the 937-AND network."""
from collections import Counter,defaultdict
from itertools import combinations
from pathlib import Path
import json, tempfile, os
from aig import read, Graph, tables, sweep, verify
from resub.run import oracle

BASE = os.getenv('SQUISH_BASE','unordered')
ROOT = Path('results/windows')/BASE
SOURCE = Path('results/dyck16')/(BASE+'.aag')
g,outs = read(SOURCE)
gates = dict(enumerate(g.nodes,16))
mask,inputs = tables(15)
target = oracle(15)


def simulate(edits):
    vals = [0,*inputs]
    def lit(t):
        return vals[t//2]^(mask if t&1 else 0)
    for i,(a,b) in gates.items():
        vals.append(edits[i] if i in edits else lit(a)&lit(b))
    return vals,[lit(t) for t in outs]


def candidates():
    uses = Counter(t//2 for pair in g.nodes for t in pair)
    positions = defaultdict(int)
    for i,t in enumerate(outs):
        uses[t//2] += 1
        positions[t//2] |= 1<<(i//2)
    downstream = defaultdict(int)
    for i in reversed(gates):
        for t in gates[i]:
            positions[t//2] |= positions[i]
            downstream[t//2] |= downstream[i]|(1<<i)
    def cone(roots):
        queue = list(roots)
        used = Counter()
        for i in queue:
            for t in gates[i]:
                j = t//2
                used[j] += 1
                if j>15 and used[j]==uses[j]:
                    queue.append(j)
        return sorted(set(used)-set(queue)),sorted(queue)
    pairs = defaultdict(set)
    for i in gates:
        for j in cone([i])[0]:
            pairs[j].add(i)
    for a,b in sorted({pair for s in pairs.values() for pair in combinations(sorted(s),2)}):
        if downstream[a]>>b&1 or positions[a]==positions[b]:
            continue
        leaves,inner = cone([a,b])
        if 4<=len(leaves)<=5 and 4<=len(inner)<=7:
            yield dict(roots=[a,b],leaves=leaves,inner=inner,positions=[positions[a],positions[b]])


def relation(w):
    vals,original = simulate({})
    if original!=target:
        raise ValueError('baseline')
    rows = [mask]
    for i in w['leaves']:
        rows = [r & (mask^vals[i]) for r in rows]+[r & vals[i] for r in rows]
    allowed = [[] for _ in rows]
    for code in range(4):
        _,ys = simulate({r:mask if code>>j&1 else 0 for j,r in enumerate(w['roots'])})
        bad = 0
        for u,v in zip(ys,target):
            bad |= u^v
        for k,row in enumerate(rows):
            if not row&bad:
                allowed[k].append(code)
    return allowed


def original(w):
    ids = {v:j+1 for j,v in enumerate(w['leaves'])}
    rows = []
    for v in w['inner']:
        rows.append([ids[t//2]*(-1 if t&1 else 1) for t in gates[v]])
        ids[v] = len(ids)+1
    return dict(gates=rows,out=[ids[r] for r in w['roots']])


def trial(w,expr):
    if not isinstance(expr,dict) or set(expr)!={'gates','out'}:
        return dict(error='JSON keys')
    pairs,outputs = expr['gates'],expr['out']
    if not isinstance(pairs,list) or len(pairs)>12 or not isinstance(outputs,list) or len(outputs)!=2:
        return dict(error='length')
    count = len(w['leaves'])
    for i,pair in enumerate(pairs+[outputs]):
        if not isinstance(pair,list) or len(pair)!=2 or any(type(x)!=int or not 1<=abs(x)<=count+i for x in pair):
            return dict(error=f'bad inputs at row {i}')
    for row,legal in enumerate(w['allowed']):
        bits = [None]+[(row>>j)&1 for j in range(count)]
        def value(x):
            return bits[abs(x)]^int(x<0)
        for a,b in pairs:
            bits.append(value(a)&value(b))
        code = value(outputs[0])+2*value(outputs[1])
        if code not in legal:
            return dict(error='counterexample',row=row,got=code,allowed=legal)
    h = Graph(15)
    memo = dict(enumerate([0,*h.inputs]))
    def copy(i):
        if i not in memo:
            if i in w['roots']:
                wires = [None]+[copy(j) for j in w['leaves']]
                def lit(x):
                    return wires[abs(x)]^int(x<0)
                for a,b in pairs:
                    wires.append(h.and_(lit(a),lit(b)))
                memo.update((r,lit(t)) for r,t in zip(w['roots'],outputs))
            else:
                memo[i] = h.and_(*(copy(t//2)^(t&1) for t in gates[i]))
        return memo[i]
    h,ys = sweep(h,[copy(t//2)^(t&1) for t in outs])
    with tempfile.TemporaryDirectory() as d:
        dst = Path(d)/'trial.aag'
        h.write(dst,ys)
        result = verify(dst,15,target)
        if result['mismatches']:
            raise ValueError('relation failed',w,expr)
        if result['ands']<len(g.nodes):
            import hashlib
            name = hashlib.sha256(dst.read_bytes()).hexdigest()+'.aag'
            (ROOT/name).write_bytes(dst.read_bytes())
            result['file'] = name
    return result


def solve(w):
    import z3 as z
    n = len(w['leaves'])
    d = len(w['inner'])-1
    s = z.Solver()
    s.set(timeout=10000)
    width = 1<<n
    words = [z.BitVecVal(x,width) for x in tables(n)[1]]
    def select(name,count):
        idx = z.Int(name)
        s.add(1<=idx,idx<=count)
        inv = z.Bool('inv'+name)
        v = words[0]
        for j in range(1,count):
            v = z.If(idx==j+1,words[j],v)
        return idx,inv,z.If(inv,~v,v)
    pairs = []
    for i in range(d):
        a,b = select('a'+str(i),n+i),select('b'+str(i),n+i)
        s.add(a[0]<b[0])
        pairs.append([a,b])
        words.append(a[2]&b[2])
    ys = [select('o'+str(i),len(words)) for i in range(2)]
    for j,legal in enumerate(w['allowed']):
        if len(legal)<4:
            s.add(z.Or(*[z.And(*[z.Extract(j,j,y[2])==((code>>k)&1) for k,y in enumerate(ys)]) for code in legal]))
    status = s.check()
    if status!=z.sat:
        return dict(status=str(status))
    m = s.model()
    def signed(x):
        return m.eval(x[0]).as_long()*(-1 if z.is_true(m.eval(x[1])) else 1)
    expr = dict(gates=[[signed(a),signed(b)] for a,b in pairs],out=list(map(signed,ys)))
    return dict(status='sat',expr=expr,score=trial(w,expr))


def prepare():
    ROOT.mkdir(exist_ok=True)
    items = [w for w in candidates() if len(w['leaves'])==len(w['inner'])]
    for w in items:
        w['allowed'] = relation(w)
        w['reference'] = original(w)
        if trial(w,w['reference'])['ands']!=len(g.nodes):
            raise ValueError(w)
    (ROOT/'cuts.json').write_text(json.dumps(items,separators=(',',':')))
    return items


if __name__=='__main__':
    from multiprocessing import Pool
    items = prepare()
    with Pool(4) as pool:
        rows = pool.map(solve,items)
    (ROOT/'control.json').write_text(json.dumps(rows,indent=2))
    print(Counter(r['status'] for r in rows))
