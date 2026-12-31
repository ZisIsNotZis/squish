"""Use causal prefixes to compare all sampled lengths in one pass per lane."""
import json,os,hashlib
from pathlib import Path
from array import array
from long_scale import vectors
from long_oracle import predict

root=Path(os.getenv('SQUISH_SCALE_DIR','_private/spatial/scale'))
records=json.loads(Path('results/long/scale.json').read_text())
expected=array('Q')
for row in records:
    n=row['tokens']
    raw=(root/f'{n}.bits').read_bytes()
    assert len(raw)==16*(n-1)
    assert hashlib.sha256(raw).hexdigest()==row['best']['predictions']
    assert raw.startswith(expected.tobytes())
    expected=array('Q')
    expected.frombytes(raw)
inputs=vectors(n)
for lane in range(64):
    labels=predict([(x>>lane)&1 for x in inputs])
    actual=[((x>>lane)&1)+2*((y>>lane)&1) for x,y in zip(expected[::2],expected[1::2])]
    if actual!=labels:
        raise ValueError((lane,next((i,u,v) for i,(u,v) in enumerate(zip(actual,labels)) if u!=v)))
data=dict(lanes=64,positions=n-1,lengths=[r['tokens'] for r in records],
          checked_unique=64*(n-1),mismatches=0,strict_prefix=True,
          oracle_sha256=hashlib.sha256(Path('long_oracle.py').read_bytes()).hexdigest())
print(data)
Path('results/long/cross.json').write_text(json.dumps(data,indent=2)+'\n')
