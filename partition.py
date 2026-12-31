# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = ["z3-solver==4.15.4.0"]
# ///
"""Synthesize disjoint groups of output bits, optionally rehash the union."""
import hashlib, json, tempfile, time
from pathlib import Path
from aig import Graph, read, bdd, verify, sweep
from compare import abc, SAT
from dyck_opt import simulate
from resub.run import oracle

ROOT = Path("results/partition")


def experiment(name,n,tt,labels,folder):
    start = time.monotonic()
    parts = []
    for k in sorted(set(labels)):
        idx = [i for i,key in enumerate(labels) if key==k]
        g,o = bdd(n,[tt[i] for i in idx],list(reversed(range(n))))
        src,dst = folder/'in.aag',folder/'out.aag'
        g.write(src,o)
        if g.nodes:
            abc(src,dst,SAT)
            g,o = read(dst)
        parts.append((k,idx,g,o))
    result = dict(parts=[(k,len(idx),len(g.nodes)) for k,idx,g,o in parts])
    for share in (False,True):
        graph = Graph(n,share)
        outputs = [None]*len(tt)
        for k,idx,g,o in parts:
            mapping = [0,*graph.inputs]
            def remap(x):
                return mapping[x//2]^(x&1)
            for a,b in g.nodes:
                mapping.append(graph.and_(remap(a),remap(b)))
            for i,x in zip(idx,o,strict=True):
                outputs[i] = remap(x)
        graph,outputs = sweep(graph,outputs)
        key = 'rehash' if share else 'separate'
        path = ROOT/f'{name}_{key}.aag'
        graph.write(path,outputs)
        check = verify(path,n,tt)
        if check['mismatches']:
            raise ValueError(name,check)
        result[key] = dict(**check,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    result['seconds'] = time.monotonic()-start
    print(name,result['separate']['ands'],result['rehash']['ands'])
    return result


def run():
    ROOT.mkdir(exist_ok=True)
    report = {}
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        for n in (7,15):
            tt = oracle(n)
            for mode in ('joint','position'):
                name = f'labels{n+1}_{mode}'
                groups = [i//2 if mode=='position' else 0 for i in range(len(tt))]
                report[name] = experiment(name,n,tt,groups,folder)
        base = Path('results/internal')
        tt = simulate(base/'all_raw.aag')
        bits = json.loads((base/'all_bits.json').read_text())
        for m,mode in enumerate(('joint','position','layer','module')):
            groups = [(0,p,int(k.split('_')[1]),k)[m] for k,p,_ in bits]
            name = 'internal_'+mode
            report[name] = experiment(name,15,tt,groups,folder)
    (ROOT/'report.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    run()
