"""Compile periodic-position Dyck into an acyclic network of AND templates."""
import ast, json, time, hashlib, sys
from array import array
from pathlib import Path
from aig import Graph
from dyck import load, apply, merge
from sparse_readout import classify_sparse

OUT = Path('results/long')


def step(g, count, age, hit):
    def inc(bits, carry):
        out = []
        for x in bits:
            out.append(g.xor(x, carry))
            carry = g.and_(x, carry)
        return out, carry
    nxt, overflow = inc(count, hit)
    older = empty = 0
    for x, y, c in zip(nxt, age, count):
        older = g.mux(g.xor(x, y), y, older)
        empty = g.or_(empty, c)
    take = g.and_(hit, g.or_(empty ^ 1, g.and_(overflow ^ 1, older)))
    new_age = [g.mux(hit, int(i == 0), x) for i, x in enumerate(inc(age, 1)[0])]
    return nxt, new_age, take


class Front(Graph):
    def __init__(self, n, limit=120000, share_controls=False):
        super().__init__(n)
        self.limit = limit
        self.controls = {} if share_controls else None
        self.nodes = array('I')

    def and_(self, a, b):
        if a < b:
            a, b = b, a
        if not b or a == b ^ 1:
            return 0
        if b == 1 or a == b:
            return a
        if len(self.cache) > self.limit:
            self.cache.clear()
        k = (a << 32) | b
        if k not in self.cache:
            self.nodes.extend((a, b))
            self.cache[k] = 2 * len(self.inputs) + len(self.nodes)
        return self.cache[k]


def pick(g, cond, yes, no):
    return {k:x for k in sorted(yes.keys() | no.keys())
            if (x := g.mux(cond, yes.get(k, 0), no.get(k, 0)))}


def positions(g, queries, values, pred):
    # Each residue r occurs at r + 16k. Compare nearest strict predecessor
    # with self, whose priority is the inclusive match count.
    residues = {}
    out = []
    for i, q in enumerate(queries):
        row = {}
        for t, active in q.items():
            if t not in residues:
                residues[t] = [r for r in range(16) if pred(t, r)]
            rs = residues[t]
            prev = max((i-1 - (i-1-r)%16 for r in rs), default=-1)
            count = sum((i-r)//16+1 for r in rs)
            j = i if i%16 in rs and (prev < 0 or count < i-prev) else max(0, prev)
            for k, v in values[j].items():
                merge(g, row, k, g.and_(active, v))
        out.append(row)
    return out


def dynamic(g, keys, queries, values, pred, transition=step):
    n = len(keys)
    w = (n-1).bit_length()
    domain = sorted(set().union(*keys))
    groups = {}
    for t in sorted(set().union(*queries)):
        subset = tuple(k for k in domain if pred(t, k))
        groups.setdefault(subset, []).append(t)
    out = [{} for _ in keys]
    for subset, ts in groups.items():
        # Across heads, keys can be identical while query and payload
        # differ. Only match and selection depend exclusively on keys.
        cache_key = (id(keys), subset)
        control = None if g.controls is None else g.controls.get(cache_key)
        fresh = control is None
        if fresh and g.controls is not None:
            control = g.controls[cache_key] = array('I')
        count = age = [0]*w
        last = values[0]
        for i, (key, q, v) in enumerate(zip(keys, queries, values)):
            active = 0
            if fresh:
                hit = 0
                for k in subset:
                    hit = g.or_(hit, key.get(k, 0))
            else:
                hit,take = control[2*i:2*i+2]
            for t in ts:
                active = g.or_(active, q.get(t, 0))
            if fresh:
                take = 0
                if subset:
                    count, age, take = transition(g, count, age, hit)
                if control is not None:
                    control.extend((hit,take))
            if active:
                for k, x in pick(g, take, v, last).items():
                    merge(g, out[i], k, g.and_(x, active))
            last = pick(g, hit, v, last)
    return out


def compile_front(n, run, fn, *, limit=120000, share_controls=False, transition=step):
    g = Front(n-1, limit, share_controls)
    h = {'tokens':[{'<s>':1}]+[{'(':x^1,')':x} for x in g.inputs],
         'positions':[{i%16:1} for i in range(n)],'ones':[{'_':1}]*n}
    for v in run.body:
        if not isinstance(v, ast.Assign):
            continue
        key = getattr(v.targets[0], 'id', '')
        if key.endswith('_pattern'):
            keys, queries, pred = [a.id for a in v.value.args]
        elif key.endswith('_outputs'):
            if key.startswith('attn'):
                vals = h[v.value.args[1].id]
                if keys == 'positions':
                    h[key] = positions(g, h[queries], vals, fn[pred])
                else:
                    assert keys == 'mlp_0_1_outputs'
                    h[key] = dynamic(g, h[keys], h[queries], vals, fn[pred], transition)
            else:
                source = v.value.generators[0].iter
                cols = [source] if isinstance(source, ast.Name) else source.args
                h[key] = [apply(g, fn[v.value.elt.func.id], *args)
                          for args in zip(*(h[c.id] for c in cols))]
    assert len(h) == 39
    return g, h


def signature(h, i):
    # Map first occurrence of each wire to a fresh template input.
    mapping = {0:0}
    rows = []
    for name, seq in h.items():
        items = []
        for key, lit in sorted(seq[i].items()):
            x = mapping.setdefault(lit >> 1, 2*len(mapping))
            items.append((str(key), x ^ (lit&1)))
        rows.append((name, tuple(items)))
    return tuple(rows), tuple(mapping)[1:]


def cell(sig, weights, size, optimized):
    g = Graph(size)
    if optimized:
        from long_scores import build
        rows = [[(lit, weights[name,k]) for k,lit in items] for name,items in sig]
        y = build(g, rows)
    else:
        cats = {name:[dict(items)] for name,items in sig}
        y, _ = classify_sparse(g, cats, weights, 0)
    from aig import sweep
    return sweep(g, y)[:2]


def write_net(path, g, cells, instances, vectors):
    assert sys.byteorder == 'little' and array('I').itemsize == 4
    with path.open('wb') as f:
        def emit(*xs):
            array('I', xs).tofile(f)
        emit(len(g.inputs),len(g.nodes)//2)
        g.nodes.tofile(f)
        array('Q', vectors).tofile(f)
        emit(len(cells))
        for t, y in cells:
            emit(len(t.inputs),len(t.nodes))
            array('I',(x for pair in t.nodes for x in pair)).tofile(f)
            emit(*y)
        for j, ids in instances:
            emit(j,*ids)


def vectors(n):
    import random
    r = random.Random(731)
    return [(r.getrandbits(60)<<4) | 2 | (i%2<<2) | ((1-i%2)<<3)
            for i in range(n-1)]


def optimize(t, y, root):
    from compare import abc, LOCAL
    from aig import read
    src, dst = root/'before.aag', root/'after.aag'
    if not t.nodes:
        return t,y
    t.write(src,y)
    abc(src,dst,LOCAL)
    result = read(dst)
    key = hashlib.sha256(src.read_bytes()).hexdigest()
    (root/(key+'.log')).write_bytes(dst.with_suffix('.log').read_bytes())
    assert len(t.inputs)==len(result[0].inputs)
    return result


def distinct(n, raw):
    def canonical(x):
        return min(x,x^((1<<64)-1))
    free = {canonical(x) for x in [0,*vectors(n)]}
    ys = array('Q')
    ys.frombytes(raw)
    return len({canonical(x) for x in ys} - free)


def run_size(n, root, exe, cache):
    import subprocess
    run, fn, W, _ = load()
    start = time.monotonic()
    g, h = compile_front(n, run, fn)
    lib, instances, lookup = [], [], {}
    for i in range(1,n):
        sig, ids = signature(h,i)
        if sig not in lookup:
            if sig not in cache:
                base = cell(sig,W,len(ids),False)
                cache[sig] = [base,cell(sig,W,len(ids),True),optimize(*base,root)]
            lookup[sig] = len(lib)
            lib.append(cache[sig])
        instances.append((lookup[sig], ids))
    del h
    info = dict(tokens=n,front=len(g.nodes)//2,templates=len(lib))
    expected = None
    for label in ('sparse','heap','best'):
        cells = [min(c[::2],key=lambda t:len(t[0].nodes)) if label=='best' else c[int(label=='heap')] for c in lib]
        path = root / f'{n}-{label}.net'
        write_net(path,g,cells,instances,vectors(n))
        with path.open('rb') as f:
            p = subprocess.run([exe], stdin=f, capture_output=True,check=True)
        with path.open('rb') as f:
            sha = hashlib.file_digest(f,'sha256').hexdigest()
        if expected is not None:
            assert expected == p.stdout
        expected = p.stdout
        assert len(expected)==16*(n-1)
        (root/f'{n}.bits').write_bytes(expected)
        count, depth = map(int,p.stderr.split())
        info[label] = dict(readout=count,ands=count+info['front'],depth=depth,sha256=sha,
                           predictions=hashlib.sha256(expected).hexdigest())
    info['distinct_lower']=distinct(n,expected)
    info['seconds']=round(time.monotonic()-start,3)
    return info


if __name__=='__main__':
    import subprocess
    import os
    root = Path(os.getenv('SQUISH_SCALE_DIR', '_private/spatial/scale'))
    root.mkdir(parents=True,exist_ok=True)
    exe = root/'eval'
    subprocess.run(['g++','-O3','-std=c++17','long_eval.cpp','-o',exe],check=True)
    cache = {}
    OUT.mkdir(parents=True,exist_ok=True)
    sizes = list(map(int,sys.argv[1:])) or [2**i for i in range(3,15)]
    data = []
    for n in sizes:
        data.append(run_size(n,root,exe,cache))
        print(data[-1],flush=True)
    (OUT/('scale.json' if not sys.argv[1:] else 'smoke.json')).write_text(json.dumps(data,indent=2)+'\n')
