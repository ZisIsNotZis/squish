"""Count gate incidence in a fixed DAG, without attributing causality to overlap."""
from collections import Counter
import hashlib
import json
from pathlib import Path
from aig import read


def audit(path, groups):
    g, outs = read(path)
    n = len(g.inputs)
    report = {'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'ands': len(g.nodes)}
    for name, labels in groups.items():
        keys = sorted(set(labels))
        mask = {key:1<<i for i,key in enumerate(keys)}
        reach = [0]*(1+n+len(g.nodes))
        for t,k in zip(outs,labels,strict=True):
            reach[t//2] |= mask[k]
        for i in range(len(g.nodes)-1,-1,-1):
            a,b = g.nodes[i]
            reach[a//2] |= reach[n+1+i]
            reach[b//2] |= reach[n+1+i]
        freq = Counter(reach[n+1:])
        if freq[0]:
            raise ValueError((path,'dead gates',freq[0]))
        counts = Counter()
        for m,c in freq.items():
            counts[m.bit_count()] += c
        costs = [sum(c for m,c in freq.items() if m & mask[k]) for k in keys]
        if sum(costs)!=sum(i*c for i,c in counts.items()):
            raise ValueError("inconsistent cone accounting")
        report[name] = dict(groups=keys, separate=sum(costs), shared=len(g.nodes)-counts[1],
                            by_group=costs, by_multiplicity=dict(sorted(counts.items())))
    return report


def run():
    base = Path('results/internal')
    bits = json.loads((base/'all_bits.json').read_text())
    groups = dict(position=[p for k,p,_ in bits],layer=[int(k.split('_')[1]) for k,p,_ in bits],
                  module=[k for k,p,_ in bits])
    result = {}
    for key in ['all_raw','all_raw_sat','all_bdd','all_bdd_sat']:
        result[key] = audit(base/(key+'.aag'),groups)
    for n in [8,16]:
        root = Path(f'results/dyck{n}')
        cert = json.loads((root/'certificate.json').read_text())
        for key in ['raw','structured','raw_sat','reverse','reverse_sat',cert['best']]:
            row = audit(root/(key+'.aag'),dict(position=[i for i in range(1,n) for _ in range(2)]))
            for field in ('sha256','ands'):
                if row[field]!=cert['stages'][key][field]:
                    raise ValueError(key)
            result[f'{n}/{key}'] = row
    for k,r in result.items():
        print(k,r['ands'],[(a,b['shared'],b['separate']) for a,b in r.items() if isinstance(b,dict)])
    Path('results/cones.json').write_text(json.dumps(result,indent=2))


if __name__=='__main__':
    run()
