"""A uniform retained set of categorical channels across all positions."""
from verify_support import labels,cols,words,names,proofs,root,possible,reduce_sets
import json
# Each example is a tuple of 37 categorical values. One-hot codes are local to a position.
data=[]
cuts={}
def conflict(i,x,y):
    a,b=data[i-1][x],data[i-1][y]
    c=sum(1<<j for j,(s,t) in enumerate(zip(a,b)) if s!=t)
    if not c: raise ValueError(i,x,y)
    cuts[c]=(i,x,y)
for pos in range(1,16):
    idx=[(names.index(k),w) for (k,i,c),w in zip(cols,words) if i==pos]
    rows=[]
    for x in range(1<<pos):
        r=bytearray(37)
        r[names.index("tokens")]=(x>>(pos-1))&1
        for j,(n,w) in enumerate(idx,1):
            if (w[x//8]>>(x%8))&1:r[n]=j
        rows.append(bytes(r))
    data.append(rows)
    for x,y in proofs[pos-1]["witnesses"]:conflict(pos,x,y)
def choose(xs,k):
    if not xs:return 0
    for i in range(37):
        b=1<<i
        if xs[0]&b:
            rest=tuple(t for t in xs if not t&b)
            if possible(rest,k-1):return b|choose(rest,k-1)
    raise ValueError(k)
k=max(p["minimum"] for p in proofs)
while True:
    xs=reduce_sets(cuts)
    while not possible(xs,k):k+=1
    mask=choose(xs,k)
    chosen=[i for i in range(37) if mask>>i&1]
    before=len(cuts)
    for pos,rows in enumerate(data,1):
        seen={}
        for x,r in enumerate(rows):
            key=bytes(r[i] for i in chosen)
            y=seen.setdefault(key,x)
            if labels[x][pos-1]!=labels[y][pos-1]:conflict(pos,x,y)
    if len(cuts)==before:break
if possible(xs,k-1) or len(chosen)!=k:raise ValueError(k)
result=dict(minimum=k,selected=[names[i] for i in chosen],omitted=[n for i,n in enumerate(names) if i not in chosen],witnesses=[cuts[c] for c in xs])
print(k,result["omitted"],len(xs))
(root/"joint.json").write_text(json.dumps(result,indent=2))
for c in xs:
    print(c.bit_count(),*[n for i,n in enumerate(names) if c>>i&1])
