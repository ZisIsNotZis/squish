"""Exact shared word DAG of the entire 768-by-768 frozen integer accumulator."""
from pathlib import Path
import json,hashlib,time,resource,struct
from array import array
src=Path("models/artifacts")
root=Path("results/dense")
root.mkdir(exist_ok=True)
meta=json.loads((src/"extracted-metadata.json").read_text())["first_quantized_linear"]
data=(src/"linear_weight.bin").read_bytes()
assert hashlib.sha256(data).hexdigest()==meta["sha256"]=="7e91951ebbefeec9e5d74bd39dfe8a156464ba44fa8e7b07cb5a4e7224af6298"
assert meta["input_zero_point"]==93 and set(meta["weight_zero_point"])=={0}
N=768
def build(weights,planes,block=0):
    # Node i = disjoint sum of centered input lanes. Zero is the empty set.
    children=array('I')
    level=list(range(N+1))
    counts=[]
    def join(a,b):
        if not a or not b:return a or b
        children.extend((a,b))
        level.append(1+max(level[a],level[b]))
        return len(level)-1
    level[:]=[0]*len(level)
    columns=[]
    for j in range(N):
        for bit in range(8):
            w=weights[j::N]
            columns.append(int.from_bytes(bytes(sum(((w[k+t]>>bit)&1)<<t for t in range(8)) for k in range(0,N,8)),"little"))
    naive=sum(c.bit_count()-1 for c in columns if c)
    patterns=columns
    # Hierarchical split into contiguous half blocks. Cached only within a block.
    def rec(start,size,patterns):
        if size==1:return {p:start+1 if p else 0 for p in patterns}
        half=size//2
        if block and size>block:half=max(1,(size//block)//2)*block
        mask=(1<<half)-1
        l=rec(start,half,{p&mask for p in patterns})
        r=rec(start+half,size-half,{p>>half for p in patterns})
        out={p:join(l[p&mask],r[p>>half]) for p in sorted(patterns)}
        return out
    table=rec(0,N,set(patterns))
    outputs=array("I",[table[c] for c in columns])
    if planes:
        assert children.itemsize==4
        import sys
        assert sys.byteorder=="little"
        (root/"subsets.bin").write_bytes(children.tobytes()+outputs.tobytes())
    return dict(unshared_sums=naive,shared_sums=len(children)//2,max_sum_depth=max(level),distinct_vectors=len(set(columns)),readout_add_sub=7*N,centering=N)
start=time.monotonic()
sizes={b:build(data,False,b)["shared_sums"] for b in (0,6,7,8,9,10,11,12,13,14,15,16)}
best=min(sizes,key=sizes.get)
real=build(data,True,best)
# Preserve each output weight histogram while destroying alignment across columns.
import random
control_counts=[]
for seed in range(5):
    r=random.Random(seed)
    control=bytearray(data)
    for j in range(N):
        w=control[j::N]
        r.shuffle(w)
        control[j::N]=w
    control_counts.append(build(control,False,best))
summary=dict(trained=real,blocks=sizes,best=best,shuffled=control_counts,seconds=time.monotonic()-start,peak_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
(root/"counts.json").write_text(json.dumps(summary,indent=2))
print(summary)
