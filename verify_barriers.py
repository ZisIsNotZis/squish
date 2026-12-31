"""Replay cut networks without the compiler, ABC, or upstream weight files."""
import hashlib, json
from pathlib import Path
from aig import read, tables
from resub.run import oracle


def replay(n):
    root = Path(f'results/barriers/n{n+1}')
    report = json.loads((root/'report.json').read_text())
    pins = json.loads((root/'pinned.json').read_text())
    mask,inputs = tables(n)
    expected = oracle(n)
    def wire(t,vals):
        return vals[t//2] ^ (mask if t&1 else 0)
    def evaluate(name,info,values):
        path = root/(name+'.aag')
        if hashlib.sha256(path.read_bytes()).hexdigest()!=info['sha256']:
            raise ValueError(name)
        g,o = read(path)
        if len(values)!=len(g.inputs):
            raise ValueError('ports')
        v = [0,*values]
        for a,b in g.nodes:
            v.append(wire(a,v)&wire(b,v))
        return [wire(t,v) for t in o]
    seen = {}
    for mode in ('local','sat'):
        for m in range(8):
            ports = dict(enumerate([0,*inputs]))
            cuts = [0]+[i for i in (1,2,3) if m & (1<<(i-1))]+[4]
            for a,b in zip(cuts,cuts[1:]):
                name = f'{a}-{b}-{mode}'
                info = report['segments'][name]
                args = [ports[i] for i in info['inputs']]
                if name not in seen:
                    seen[name] = args,evaluate(name,info,args)
                if args!=seen[name][0]:
                    raise ValueError('inconsistent inputs')
                ports.update(zip(info['exports'],seen[name][1],strict=True))
            if [wire(t,ports) for t in report['outputs']]!=expected:
                raise ValueError(mode,m)
            if mode=='sat' and m:
                order = sorted(i for i in ports if i>n)
                got = evaluate(f'pinned{m}',pins[str(m)],inputs)
                if got!=[ports[i] for i in order]:
                    raise ValueError('pinned outputs',m)
    print(n+1,len(seen),'segments, 16 assemblies and 7 additional pinned networks verified')


if __name__=='__main__':
    for n in (7,15):
        replay(n)
