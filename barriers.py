# /// script
# dependencies = ["z3-solver==4.15.4.0"]
# ///
"""All subsets of real synthesis barriers between three Transformer layers and readout."""
import hashlib, json, os, resource, subprocess, tempfile, time
from pathlib import Path
from functools import lru_cache
from itertools import pairwise
from aig import Graph, read, verify, sweep
from compare import LOCAL, SAT
from dyck import load, features
from resub.run import oracle
from sparse_readout import classify_sparse
from synthesis.abc_optimize import ABC_DEFAULT, aag_to_aig, aig_to_aag

ROOT = Path('results/barriers')


class Network(Graph):
    def __init__(self,n):
        super().__init__(n)
        self.starts = []

    def boundary(self,kind):
        if kind=='layer':
            self.cache.clear()
            self.starts.append(len(self.nodes)+len(self.inputs)+1)


def source(n):
    run,fn,w,_ = load()
    g = Network(n)
    h = features(g,run,fn)
    g.boundary('layer')
    outs = [t for i in range(1,n+1) for t in classify_sparse(g,h,w,i)[0]]
    g.boundary('layer')
    if len(g.starts)!=5:
        raise ValueError(g.starts)
    live = {t//2 for t in outs}
    for i in reversed(range(n+1,g.starts[-1])):
        if i in live:
            live.update(t//2 for t in g.nodes[i-n-1])
    return g,outs,live


def segment(g,outs,live,start,end):
    n = len(g.inputs)
    lo,hi = g.starts[start],g.starts[end]
    def fanins(i):
        return g.nodes[i-n-1]
    inputs = sorted({t//2 for i in range(lo,hi) if i in live for t in fanins(i) if 0<t//2<lo})
    used = {t//2 for i in range(hi,g.starts[-1]) if i in live for t in fanins(i)}
    exports = sorted(i for i in used.union(t//2 for t in outs) if lo<=i<hi)
    h = Graph(len(inputs),False)
    mapping = {0:0,**dict(zip(inputs,h.inputs))}
    for i in range(lo,hi):
        if i in live:
            mapping[i] = h.and_(*(mapping[t//2]^(t&1) for t in fanins(i)))
    return inputs,exports,h,[mapping[i] for i in exports]


def assemble(n,outs,parts):
    h = Graph(n,False)
    ports = dict(enumerate([0,*h.inputs]))
    for inputs,exports,g,ys in parts:
        mapping = [0]+[ports[i] for i in inputs]
        def remap(t):
            return mapping[t//2]^(t&1)
        for a,b in g.nodes:
            mapping.append(h.and_(remap(a),remap(b)))
        for i,t in zip(exports,ys,strict=True):
            ports[i] = remap(t)
    return sweep(h,[ports[t//2]^(t&1) for t in outs])


def run(n,root,smoke=False):
    start = time.monotonic()
    g,outs,live = source(n)
    expected = oracle(n)
    folder = root/f'n{n+1}'
    folder.mkdir(exist_ok=True,parents=True)
    report = dict(starts=g.starts,segments={},trials={})
    @lru_cache(None)
    def build(i,j,mode):
        if mode=='original':
            return segment(g,outs,live,i,j)
        inputs,exports,h,ys = build(i,j,'original')
        name = f'{i}-{j}-{mode}'
        t = time.monotonic()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            src,dst = p/'in.aig',p/'out.aig'
            h.write(p/'in.aag',ys)
            aag_to_aig(p/'in.aag',src)
            commands = SAT if mode=='sat' else LOCAL
            subprocess.run([ABC_DEFAULT,'-c',f'read_aiger {src}; {commands}; write_aiger -s {dst}'],
                           check=True,timeout=180,stdout=subprocess.DEVNULL)
            path = folder/(name+'.aag')
            aig_to_aag(dst,path)
        net,y = read(path)
        if len(net.inputs)!=len(inputs) or len(y)!=len(exports):
            raise ValueError(name)
        report['segments'][name] = dict(inputs=inputs,exports=exports,ands=len(net.nodes),
            seconds=time.monotonic()-t,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        return inputs,exports,net,y

    for mode in (['original'] if smoke else ['original','local','sat']):
        for mask in range(8):
            cuts = [0]+[i for i in range(1,4) if mask>>(i-1)&1]+[4]
            parts = [build(i,j,mode) for i,j in pairwise(cuts)]
            graph,ys = assemble(n,outs,parts)
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp)/'trial.aag'
                graph.write(path,ys)
                check = verify(path,n,expected)
                if check['mismatches']:
                    raise ValueError(mode,mask,check)
                report['trials'][f'{mode}_{mask}'] = dict(**check,cuts=cuts,
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    report.update(seconds=time.monotonic()-start,peak_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  child_peak_KiB=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                  abc=hashlib.sha256(ABC_DEFAULT.read_bytes()).hexdigest(),outputs=outs)
    (folder/'report.json').write_text(json.dumps(report,indent=2))
    print(n+1,[(k,v['ands']) for k,v in report['trials'].items()])


if __name__=='__main__':
    if os.getenv('PYTHONHASHSEED')!='0':
        raise SystemExit('Set PYTHONHASHSEED=0')
    for n in (7,15):
        run(n,ROOT)
