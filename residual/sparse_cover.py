"""Sparse multi-output cube cover for the 16-token exact residual."""
from pathlib import Path
import sys
import json, time, hashlib
import resource
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aig import Graph, read, tables, verify
from bench import truth

ROOT = Path(__file__).resolve().parents[1] / "results/dyck16"
OUT = Path(__file__).resolve().parent
N = 15

def simulate(path):
    g, outs = read(path)
    mask, ins = tables(len(g.inputs))
    vals = [0, *ins]
    def lit(x): return vals[x // 2] ^ (mask if x & 1 else 0)
    for a,b in g.nodes: vals.append(lit(a) & lit(b))
    return [lit(x) for x in outs]

def machine(g):
    state = [1]
    outs = []
    for x in g.inputs:
        state = [g.mux(x, state[j+1] if j+1 < len(state) else 0,
                       state[j-1] if j else 0) for j in range(len(state)+1)]
        active = 0
        for y in state[1:]: active = g.or_(active,y)
        outs.extend([active,state[0]])
    return outs

def primes(minterms, n):
    """Generate all prime implicants as (value, fixed-bit-mask)."""
    current = {(x, (1 << n) - 1) for x in minterms}
    result = set()
    while current:
        used, nxt = set(), set()
        bymask = {}
        for value, mask in current: bymask.setdefault(mask, []).append(value)
        for mask, values in bymask.items():
            vals = set(values)
            bits = mask
            while bits:
                bit = bits & -bits; bits -= bit
                for value in values:
                    other = value ^ bit
                    if other in vals and value < other:
                        used.add((value, mask)); used.add((other, mask))
                        nxt.add((value & ~bit, mask & ~bit))
        result.update(current - used)
        current = nxt
    return result

def cube_points(cube, n):
    value, mask = cube
    pts = [value]
    for bit in range(n):
        if not (mask >> bit) & 1: pts += [x | (1 << bit) for x in pts]
    return pts

def choose_cover(functions, n):
    """Greedy shared multi-output cover, charging each cube once."""
    point_sets = [set(i for i in range(1 << n) if (f >> i) & 1) for f in functions]
    candidates = set()
    for pts in point_sets: candidates |= primes(pts, n)
    coverage = {c: set(cube_points(c, n)) for c in candidates}
    uncovered = [set(p) for p in point_sets]
    selected = []
    while any(uncovered):
        best, bestscore = None, -1
        for c, pts in coverage.items():
            eligible = [pts <= original for original in point_sets]
            hits = sum(len(pts & u) for u, ok in zip(uncovered, eligible) if ok)
            if not hits: continue
            lits = c[1].bit_count()
            touched = sum(bool(pts & u) for u, ok in zip(uncovered, eligible) if ok)
            score = hits / max(1, lits - 1 + touched)
            if score > bestscore: best, bestscore = c, score
        if best is None: raise AssertionError("cover stalled")
        selected.append(best)
        pts = coverage[best]
        uncovered = [u - pts if pts <= original else u
                     for u, original in zip(uncovered, point_sets)]
    return selected, point_sets

def build():
    expected = [int(x,16) for x in json.loads((ROOT/"compiled.json").read_text())]
    ideal_tt = simulate(ROOT/"ideal.control")
    residual = [a ^ b for a,b in zip(expected,ideal_tt)]
    nonzero = [i for i,f in enumerate(residual) if f]
    fs = [residual[i] for i in nonzero]
    start = time.perf_counter()
    cubes, points = choose_cover(fs,N)
    g = Graph(N); ideal = machine(g); terms = {}
    for value, fixed in cubes:
        ls = [g.inputs[i] ^ (0 if (value >> i)&1 else 1) for i in range(N) if (fixed >> i)&1]
        term = 1
        for x in ls: term = g.and_(term,x)
        terms[value,fixed] = term
    corr = [0] * len(expected)
    for j in range(len(fs)):
        cs = [c for c in cubes if set(cube_points(c,N)) <= points[j]]
        y = 0
        for c in cs: y = g.or_(y,terms[c])
        corr[nonzero[j]] = y
    outputs = [g.xor(base,c) for base,c in zip(ideal,corr)]
    path = OUT/"sparse_cover.aag"; g.write(path,outputs)
    check = verify(path,N,expected)
    if check["mismatches"]: raise ValueError(check)
    meta = dict(method="greedy shared prime-implicant cover", input_variables=N,
        active_outputs=nonzero, cubes=len(cubes), literals=sum(c[1].bit_count() for c in cubes),
        generation_seconds=time.perf_counter()-start, pre_abc=check,
        truth_table_sha256=hashlib.sha256((ROOT/"compiled.json").read_bytes()).hexdigest())
    (OUT/"sparse_cover.json").write_text(json.dumps(meta,indent=2)+"\n")
    return path

def build_pattern_partition():
    """Cover exact residual output-vector classes, sharing one decoder cube."""
    expected = [int(x,16) for x in json.loads((ROOT/"compiled.json").read_text())]
    ideal_tt = simulate(ROOT/"ideal.control")
    residual = [a ^ b for a,b in zip(expected,ideal_tt)]
    active = [i for i,f in enumerate(residual) if f]
    classes = {}
    for x in range(1 << N):
        code = sum(((residual[i] >> x) & 1) << j for j,i in enumerate(active))
        if code: classes.setdefault(code,set()).add(x)
    start=time.perf_counter()
    selected=[]
    for code, pts in classes.items():
        pool=primes(pts,N); uncovered=set(pts)
        while uncovered:
            c=max(pool,key=lambda q: (len(set(cube_points(q,N)) & uncovered) /
                                      max(1,q[1].bit_count()-1), q[1].bit_count()))
            covered=set(cube_points(c,N))
            selected.append((code,c)); uncovered -= covered
    g=Graph(N); terms={}
    for code,c in selected:
        value,fixed=c
        if c not in terms:
            y=1
            for i in range(N):
                if fixed>>i&1: y=g.and_(y,g.inputs[i] ^ (0 if value>>i&1 else 1))
            terms[c]=y
    corr=[0]*len(expected)
    for j,index in enumerate(active):
        y=0
        for code,c in selected:
            if code>>j&1: y=g.or_(y,terms[c])
        corr[index]=y
    outs=[g.xor(a,b) for a,b in zip(machine(g),corr)]
    path=OUT/"pattern_partition.aag"; g.write(path,outs)
    check=verify(path,N,expected)
    if check['mismatches']: raise ValueError(check)
    meta=dict(method="exact residual output-vector partition into prime cubes",
        active_outputs=active,classes=len(classes),selected_class_cubes=len(selected),
        shared_cubes=len(terms),seconds=time.perf_counter()-start,pre_abc=check)
    (OUT/"pattern_partition.json").write_text(json.dumps(meta,indent=2)+"\n")
    return path

def certify():
    """Check both proposed AAGs against the untouched exhaustive model oracle."""
    labels=(Path(__file__).resolve().parents[1]/"models/dyck/oracle16.txt").read_text().splitlines()
    if len(labels)!=(1<<N) or any(len(row)!=N or set(row)-set("FPT") for row in labels):
        raise ValueError("original oracle is incomplete or malformed")
    expected=truth(N,lambda bits:[int(ch==label) for ch in labels[sum(b<<i for i,b in enumerate(bits))] for label in "PT"])
    compiled=[int(x,16) for x in json.loads((ROOT/"compiled.json").read_text())]
    if compiled!=expected: raise ValueError("compiled.json differs from original model oracle")
    result={"oracle_sha256":hashlib.sha256((Path(__file__).resolve().parents[1]/"models/dyck/oracle16.txt").read_bytes()).hexdigest(),
            "assignments":1<<N,"candidates":{}}
    for name in ("sparse_cover","sparse_cover_sat","pattern_partition","pattern_partition_sat"):
        path=OUT/(name+".aag")
        if path.exists(): result["candidates"][name]=dict(path=str(path.relative_to(OUT)),**verify(path,N,expected),
            sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (OUT/"certification.json").write_text(json.dumps(result,indent=2)+"\n")
    return result

if __name__ == "__main__": print(build()); print(build_pattern_partition()); print(certify())
