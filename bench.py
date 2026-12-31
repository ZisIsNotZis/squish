import argparse
import json
from pathlib import Path
import resource
import time
import sys
from aig import Graph,bdd,verify,sweep

# Frozen signed 1-bit weights and unsigned binary input. Exact integer threshold.
ROWS = ((1,1,1,-1,1,-1,-1,1), (1,1,1,-1,1,1,-1,-1), (-1,-1,-1,1,-1,1,1,-1))
def linear(bits):
    return [int(sum(w*b for w,b in zip(row,bits)) >= 1) for row in ROWS]

def network(g,structured):
    outputs = []
    for row in ROWS:
        terms = [x^(w<0) for x,w in zip(g.inputs,row)]
        threshold = 1+row.count(-1)
        if structured:
            sums = [1]+[0]*threshold
            for x in terms:
                sums = [1]+[g.mux(x,sums[j-1],sums[j]) for j in range(1,threshold+1)]
            outputs.append(sums[-1])
        else:
            acc = [0]*4
            for carry in terms:
                for i,a in enumerate(acc):
                    acc[i],carry = g.xor(a,carry),g.and_(a,carry)
            ge = 1
            for i,x in enumerate(acc):
                ge = (g.and_ if threshold>>i&1 else g.or_)(x,ge)
            outputs.append(ge)
    return outputs

def truth(n,oracle):
    packed = None
    for x in range(1<<n):
        bits = oracle([(x>>j)&1 for j in range(n)])
        if packed is None:
            packed = [bytearray(((1<<n)+7)//8) for _ in bits]
        if len(bits)!=len(packed) or set(bits)-{0,1}:
            raise ValueError("invalid oracle")
        for buf,b in zip(packed,bits):
            buf[x//8] |= b<<(x%8)
    return [int.from_bytes(buf,"little") for buf in packed]

def run(n,layers):
    path = Path("results")/(f"tiny{n}x{layers}" if layers else "linear")
    path.mkdir(exist_ok=True,parents=True)
    if layers:
        import tiny
        oracle = lambda bits: tiny.oracle(bits,layers)
    else:
        oracle = linear
    expected = truth(n,oracle)
    (path/"oracle.json").write_text(json.dumps([hex(x) for x in expected]))
    results = {}
    for mode in (["raw","strash","functional"]+([] if layers else ["threshold"])+["bdd","reverse","mutant"]):
        start = time.perf_counter()
        if mode in ("bdd","reverse"):
            order = list(range(n))
            g,outs = bdd(n,expected,order if mode=="bdd" else order[::-1])
        else:
            g = Graph(n,mode!="raw")
            outs = tiny.compile_model(g,g.inputs,layers) if layers else network(g,mode=="threshold")
            if mode=="mutant":
                # Silently erase just one legal input cube from the first output's parity.
                cube = 1
                for x in g.inputs:
                    cube = g.and_(cube,x)
                outs = [g.xor(outs[0],cube),*outs[1:]]
        built = len(g.nodes)
        g,outs = sweep(g,outs,mode=="functional")
        seconds = time.perf_counter()-start
        file = path/(mode+".aag")
        g.write(file,outs)
        check = verify(file,n,expected)
        results[mode] = dict(**check,constructed=built,build_s=seconds, peak_process_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        print(mode,check,flush=True)
        if check["mismatches"]!=int(mode=="mutant") or (mode=="mutant" and check["first"]!=(1<<n)-1):
            raise ValueError(results)
    (path/"report.json").write_text(json.dumps(dict(python=sys.version, stages=results),indent=2)+"\n")

if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--n",type=int,default=8,choices=(8,16))
    p.add_argument("--layers",type=int,default=0)
    args = p.parse_args()
    if not args.layers and args.n!=8:
        p.error("linear requires 8 inputs")
    run(args.n,args.layers)
