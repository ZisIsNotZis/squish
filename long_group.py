"""Spatial readout by joint categorical bit planes, without runtime tables."""
from itertools import product
from functools import reduce
from aig import Graph, sweep
from sparse_readout import PAIRS, add, add_words


def build(sig, weights, size, limit):
    g = Graph(size)
    rows = [[(lit, weights[name, key]) for key, lit in items] for name, items in sig]
    width = max(2, 1 + max(sum(max(abs(w[a]-w[b]) for _, w in row)
                               for row in rows) for a, b in PAIRS).bit_length())
    groups, sizes = [], []
    for i in sorted(range(len(rows)), key=lambda i: -len(rows[i])):
        k = len(rows[i])
        j = next((j for j, n in enumerate(sizes) if n*k <= limit), len(groups))
        if j == len(groups):
            groups.append([])
            sizes.append(1)
        groups[j].append(i)
        sizes[j] *= k
    words = [[], []]
    for indices in groups:
        choices = list(product(*(rows[i] for i in indices)))
        enables = [reduce(g.and_, (lit for lit, _ in choice), 1) for choice in choices]
        for target, (a,b) in zip(words, [(0,1),(1,2)]):
            values = [sum(w[a]-w[b] for _,w in choice) for choice in choices]
            word = []
            for bit in range(width):
                mask = [(x >> bit) & 1 for x in values]
                invert = int(2*sum(mask) > len(mask))
                word.append(reduce(g.or_, (x for x, m in zip(enables, mask) if m != invert), 0) ^ invert)
            target.append(word)
    fp, pt = [add_words(g, terms, width) for terms in words]
    ft = add(g, fp, pt)
    y = [g.and_(fp[-1], pt[-1]^1), g.and_(ft[-1], pt[-1])]
    return (*sweep(g, y)[:2], groups)


def experiment(n, root):
    import json, hashlib, time, subprocess
    from collections import Counter
    from pathlib import Path
    from long_scale import load, compile_front, signature, optimize, write_net, vectors
    from long_verify import read, unpack
    start = time.monotonic()
    root.mkdir(parents=True, exist_ok=True)
    scale = Path('_private/spatial/scale')
    baseline = next(r['best'] for r in json.loads(Path('results/long/scale.json').read_text()) if r['tokens']==n)
    front, old, calls = read(scale/f'{n}-best.net', n, baseline['sha256'])
    run, fn, weights, _ = load()
    g,h = compile_front(n,run,fn)
    assert front == g.nodes
    del front
    signatures = {}
    for i,(j,ids) in enumerate(calls,1):
        sig, ports = signature(h,i)
        assert ids == ports and signatures.setdefault(j,sig) == sig
    del h
    count = Counter(j for j,_ in calls)
    lib, records = [], []
    for j, prior in enumerate(old):
        sig, size = signatures[j], prior[0]
        t,y,groups = build(sig, weights, size, 16)
        raw = len(t.nodes)
        u,z = optimize(t,y,root)
        lib.append((u,z))
        records.append(dict(index=j, uses=count[j], old=len(prior[1])//2, raw=raw, abc=len(u.nodes)))
    path = root/f'{n}.net'
    write_net(path,g,lib,calls,vectors(n))
    with path.open('rb') as f:
        digest = hashlib.file_digest(f,'sha256').hexdigest()
        f.seek(0)
        p = subprocess.run([scale/'eval'], stdin=f, capture_output=True, check=True)
    assert hashlib.sha256(p.stdout).hexdigest() == baseline['predictions']
    data = dict(tokens=n,sha256=digest,templates=records,seconds=round(time.monotonic()-start,2),
                totals={k:sum(r[k]*r['uses'] for r in records) for k in ['old','raw','abc']})
    assert data['totals']['old']==baseline['readout']
    print(data['totals'],p.stderr,flush=True)
    (root/'run.json').write_text(json.dumps(data,indent=2)+'\n')
    from long_group_check import verify
    packed, cells, actual = read(path,n,digest)
    assert packed == g.nodes and actual == calls and len(cells)==len(lib)
    for j, record in enumerate(cells):
        size, gates, outputs = unpack(record)
        u,z = lib[j]
        assert size == len(u.inputs) and gates == u.nodes and outputs == list(z)
        t,y,groups = build(signatures[j],weights,size,16)
        verify(signatures[j],weights,size,t.nodes,y,groups)
    print('all cells checked')


if __name__ == '__main__':
    from pathlib import Path
    experiment(16384, Path('_private/spatial/group'))
