# /// script
# dependencies = ["onnx==1.24.0", "numpy==2.6.0"]
# ///
"""Exact integer subset sums within fixed input blocks of each fused projection."""
from pathlib import Path
import json, hashlib
import numpy as np
import onnx
from onnx import numpy_helper

MODEL = Path('models/artifacts/model.onnx')
SHA = '85bd16e8a193cff6bc2fe330e96e6dcaf56332c59b05616dd4129a6d5b1e5a08'


def costs(w,width):
    # One code per (block, output, weight bit). Split by lowest selected lane.
    masks = np.unpackbits(w.view(np.uint8)[...,None],axis=2,bitorder='little')
    codes = np.einsum('abcd,b->acd',masks.reshape(-1,width,2304,8),1<<np.arange(width))
    # Reconstruct signed coefficients from the recursively emitted subset DAG.
    support = np.zeros((1<<width,width),dtype=np.int16)
    parent = np.arange(1<<width)
    parent &= parent-1
    for m in range(1,1<<width):
        support[m] = support[parent[m]]
        support[m,(m&-m).bit_length()-1] += 1
    separate = joint = 0
    for i,block in enumerate(codes):
        used = np.zeros((3,1<<width),dtype=bool)
        for flags,part in zip(used,np.split(block,3)):
            flags[part] = True
        for bit in range(width):
            half = 1<<bit
            used[:,::2*half] |= used[:,half::2*half]
        adds = used[:,parent!=0]
        separate += int(adds.sum())
        joint += int(adds.any(axis=0).sum())
        recovered = np.einsum('abc,b->ca',support[block],np.array([1,2,4,8,16,32,64,-128]))
        if not np.array_equal(recovered,w[i*width:(i+1)*width]):
            raise ValueError("coefficient mismatch")
    # Outside the block dictionaries, sum nonempty blocks independently per plane.
    combine = int(np.maximum((codes!=0).sum(axis=0)-1,0).sum())
    return dict(separate=separate,joint=joint,combine=combine,saved=separate-joint)


def run():
    if hashlib.sha256(MODEL.read_bytes()).hexdigest()!=SHA:
        raise ValueError("checkpoint")
    graph = onnx.load(MODEL).graph
    init = {a.name:a for a in graph.initializer}
    report = []
    for node in graph.node:
        if node.op_type!='QAttention':
            continue
        w,xz,wz = [numpy_helper.to_array(init[node.input[j]]) for j in (1,6,7)]
        if w.shape!=(768,2304) or w.dtype!=np.int8 or wz.item()!=0 or xz.dtype!=np.uint8:
            raise ValueError(node.name)
        # Bounds cover every byte input, every subtotal and signed recombination.
        bound = max(int(xz.item()),255-int(xz.item()))*768*255
        if bound>=2**31:
            raise ValueError("width")
        seed = 1742+len(report)
        shuffled = np.random.default_rng(seed).permuted(w,axis=0)
        row = dict(node=node.name,source=node.input[0],weight=node.input[1],
                   weight_sha256=hashlib.sha256(w.tobytes()).hexdigest(),
                   input_zero=int(xz.item()),bound=bound,seed=seed)
        for key,weights in [('original',w),('shuffle',shuffled)]:
            row[key] = {str(b):costs(weights,b) for b in (8,12,16)}
        report.append(row)
    if len(report)!=6:
        raise ValueError("layer count")
    Path('results/dense/qkv.json').write_text(json.dumps(dict(sha256=SHA,numpy=np.__version__,layers=report),indent=2))


if __name__=='__main__':
    run()
