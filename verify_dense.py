"""Replay the emitted word graph and recover every signed coefficient directly."""
from pathlib import Path
from struct import iter_unpack
import hashlib
root=Path("results/dense")
weights=Path("models/artifacts/linear_weight.bin").read_bytes()
assert hashlib.sha256(weights).hexdigest()=="7e91951ebbefeec9e5d74bd39dfe8a156464ba44fa8e7b07cb5a4e7224af6298"
blob=(root/"subsets.bin").read_bytes()
N=768
bits=[0]+[1<<i for i in range(N)]
depth=[0]*len(bits)
used=set()
for a,b in iter_unpack("<II",blob[:-32*N]):
    assert a and b and not bits[a]&bits[b]
    used.update((a,b))
    bits.append(bits[a]|bits[b])
    depth.append(1+max(depth[a],depth[b]))
mx=0
for j,indices in enumerate(iter_unpack("<8I",blob[-32*N:])):
    used.update(indices)
    vectors=[bits[i] for i in indices]
    for i in range(N):
        value=sum(((v>>i)&1)*c for v,c in zip(vectors,[1,2,4,8,16,32,64,-128]))
        assert value==int.from_bytes(weights[i*N+j:i*N+j+1],"little",signed=True)
    mx=max(mx,162*sum(abs(int.from_bytes(bytes([w]),"little",signed=True)) for w in weights[j::N]))
assert set(range(N+1,len(bits)))<=used
assert 162*N*255 < 2**31
print("checked",N*N,"coefficients",len(bits)-N-1,"reachable adds",max(depth),"depth",mx,"max absolute bound")
