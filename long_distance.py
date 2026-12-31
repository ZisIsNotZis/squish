"""Find and independently replay a long-distance sensitivity witness."""
import random,struct,subprocess,os,json
from pathlib import Path
from array import array
from long_oracle import predict

root=Path(os.environ.get('SQUISH_SCALE_DIR','_private/spatial/scale'))
rng=random.Random(113)
n=512
with (root/f'{n}-best.net').open('rb') as f:
    inputs,gates=struct.unpack('<II',f.read(8))
    start=8+8*gates
    f.seek(0)
    before=f.read(start)
    f.read(8*inputs)
    after=f.read()
def batch(trial):
    # Independent pairwise tests. A long run of opens suppresses most
    # hits on the learned '2' key. An early value may survive this gap.
    fill=trial%2
    xs=[]
    for _ in range(32):
        x=[rng.randrange(2) for _ in range(64)]+[fill]*(n-1-80)+[rng.randrange(2) for _ in range(16)]
        y=x.copy()
        y[rng.randrange(32,64)]^=1
        xs.extend([x,y])
    packed=array('Q',(sum(b<<i for i,b in enumerate(col)) for col in zip(*xs)))
    result=subprocess.run([root/'eval'],input=before+packed.tobytes()+after,capture_output=True,check=True)
    raw=array('Q')
    raw.frombytes(result.stdout)
    for pos in reversed(range(n-17,n-1)):
        p,t=raw[2*pos:2*pos+2]
        diff=((p^(p>>1))|(t^(t>>1))) & 0x5555555555555555
        if diff:
            lane=(diff&-diff).bit_length()-1
            return xs[lane],xs[lane+1],fill

for trial in range(80):
    pair=batch(trial)
    if not pair:continue
    a,b,fill=pair
    x,y=[z[:64]+[fill]*(16383-80)+z[-16:] for z in (a,b)]
    u,v=predict(x),predict(y)
    diff=[i for i,(p,q) in enumerate(zip(u,v)) if p!=q]
    if not diff or diff[-1]<16367:continue
    j=diff[-1]
    k=next(i for i in range(64) if x[i]!=y[i])
    data=dict(prefix=x[:64],fill=fill,repeat=16383-80,suffix=x[-16:],flip=k,
              changed_output=j,distance=j-k,labels=[u[j],v[j]],index='zero-based excluding BOS',trial=trial)
    print(data)
    Path('results/long/distant.json').write_text(json.dumps(data)+'\n')
    break
else:raise ValueError('no witness')
