"""All 512 positional addresses and all 6144 stored bits from a frozen ONNX tensor."""
import hashlib,json,time,resource,sys
from pathlib import Path
from aig import Graph,bdd,verify,sweep
from bench import truth

ROOT = Path("results/position")
WEIGHTS = Path("models/artifacts/position.bin")


def decoder(expected,k):
    g = Graph(9)
    # Shared one-hot basis, then precompute only demanded unions per row group.
    raw = k==0
    if raw:
        k = 1
    rows = [1]
    for x in g.inputs:
        rows = [g.and_(r,x^1) for r in rows]+[g.and_(r,x) for r in rows]
    if raw:
        g.cache = None
    def union(xs):
        while len(xs)>1:
            xs = [g.or_(a,b) for a,b in zip(xs[::2],xs[1::2])]+(xs[-1:] if len(xs)%2 else [])
        return xs[0] if xs else 0
    outputs = []
    for tt in expected:
        inv = int(not raw and tt.bit_count()>256)
        if inv:
            tt ^= (1<<512)-1
        groups = []
        for i in range(0,512,k):
            bits = tt>>i & ((1<<k)-1)
            if bits:
                groups.append(union([rows[i+j] for j in range(k) if bits>>j&1]))
        outputs.append(union(groups)^inv)
    return sweep(g,outputs)


def load():
    weights = WEIGHTS.read_bytes()
    if len(weights)!=512*768:
        raise ValueError("Shape changed")
    def oracle(bits):
        address = sum(x<<i for i,x in enumerate(bits))
        row = weights[address*768:(address+1)*768]
        return [(x>>j)&1 for x in row for j in range(8)]
    return weights,truth(9,oracle)


def run(mode):
    ROOT.mkdir(exist_ok=True,parents=True)
    weights,expected = load()
    start = time.perf_counter()
    if mode.startswith("decoder"):
        g,outs = decoder(expected,int(mode[7:]))
    elif mode in ("natural","reverse"):
        g,outs = bdd(9,expected,list(range(9))[::1 if mode=="natural" else -1])
    else:
        raise ValueError(mode)
    build = time.perf_counter()-start
    path = ROOT/(mode+".aag")
    g.write(path,outs)
    del g
    check = verify(path,9,expected)
    data = dict(**check,build_s=build,total_s=time.perf_counter()-start,
                peak_process_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                outputs=len(expected),distinct_rows=len(set(weights[i:i+768] for i in range(0,len(weights),768))),
                unique_bit_columns=len(set(expected)),tensor_sha256=hashlib.sha256(weights).hexdigest(),
                aag_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),python=sys.version)
    (ROOT/(mode+".json")).write_text(json.dumps(data,indent=2))
    print(mode,data,flush=True)
    if check["mismatches"]:
        raise ValueError(check)


if __name__=="__main__":
    run(sys.argv[1])
