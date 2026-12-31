"""Replay saved partitions and independently traverse each winning network by output."""
from pathlib import Path
import hashlib, json
from aig import read, verify
from resub.run import oracle
from dyck_opt import simulate

root = Path('results/partition')
report = json.loads((root/'report.json').read_text())
for name,record in report.items():
    n = 7 if name.startswith('labels8') else 15
    expected = simulate('results/internal/all_raw.aag') if name.startswith('internal') else oracle(n)
    for kind in ('separate','rehash'):
        path = root/f'{name}_{kind}.aag'
        score = verify(path,n,expected)
        if score['mismatches'] or dict(**score,sha256=hashlib.sha256(path.read_bytes()).hexdigest())!=record[kind]:
            raise ValueError(path)
    if sum(row[2] for row in record['parts'])!=record['separate']['ands']:
        raise ValueError(name)
for n in (8,16):
    path = Path(f'results/dyck{n}')
    key = json.loads((path/'certificate.json').read_text())['best']
    g,outs = read(path/f'{key}.aag')
    counts = [0]*len(g.nodes)
    for i in range(n-1):
        todo = list(outs[2*i:2*i+2])
        seen = set()
        while todo:
            j = todo.pop()//2-n
            if j>=0 and j not in seen:
                seen.add(j)
                todo.extend(g.nodes[j])
                counts[j] += 1
    row = json.loads(Path('results/cones.json').read_text())[f'{n}/{key}']['position']
    if sum(counts)!=row['separate'] or sum(c>1 for c in counts)!=row['shared']:
        raise ValueError(key)
print('16 partition circuits verified, both winning DAGs independently traversed')
