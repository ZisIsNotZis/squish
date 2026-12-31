"""Select nondominated verified graphs from both depth and cone passes."""
from pathlib import Path
import json,shutil
from aig import verify
from resub.run import oracle

root=Path('results/depth')
dest=Path('results/dyck16')
paths=sorted(root.rglob('*.aag'))
for base in ('balanced','balanced_short'):
    paths.extend(sorted((Path('results/partial')/base).glob('*.aag')))
expected=oracle(15)
records=[]
for path in paths:
    result=verify(path,15,expected)
    if result['mismatches']:raise ValueError(path)
    records.append((result['ands'],result['depth'],str(path)))
front=[]
for area,depth,src in sorted(records):
    if front and depth>=front[-1]['depth']:continue
    name=f'front_{depth}'
    shutil.copyfile(src,dest/(name+'.aag'))
    front.append(dict(name=name,ands=area,depth=depth,source=src))
(root/'frontier.json').write_text(json.dumps(front,indent=2)+'\n')
print(front)
