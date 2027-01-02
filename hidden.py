"""Lower bound for signed-edge AND DAGs by deleting hidden gates under restrictions."""
import json
from pathlib import Path
from functools import lru_cache
from aig import tables
from bench import truth

@lru_cache(None)
def basis(n):
    mask,inputs=tables(n)
    return mask,tuple(inputs),{0,*inputs,mask,*(x^mask for x in inputs)}


def normalize(n,rows):
    mask,_,free=basis(n)
    return tuple(sorted({min(x,x^mask) for x in rows if x not in free}))


def split(n,rows,j,*,cofactor=False):
    mask,cols,_=basis(n)
    # Move j to the most significant axis, then take contiguous halves.
    k=(1<<(n-1))-(1<<j)
    lanes=cols[j] & (mask^cols[-1])
    half=(1<<(1<<(n-1)))-1
    branches=[[],[]]
    changed=direct=0
    directions=[]
    count=0
    for y in rows:
        diff=(y^(y>>k))&lanes
        y ^= diff^(diff<<k)
        u,v=y&half,y>>(1<<(n-1))
        branches[0].append(u)
        branches[1].append(v)
        if u==v:
            continue
        count+=1
        changed |= u^v
        if u in (0,half) or v in (0,half):
            direct |= u^v
        directions.append((u,v) if cofactor else (u & ~v, v & ~u))
    mandatory=int(bool(changed & ~direct))
    # Keep only pairs on which every changing output changes both ways
    # across the retained set. Unchanged columns impose no constraint.
    if cofactor in ('cover','pin','unique'):
        # Without a hidden child, every changed pair needs a direct output.
        # Charge disjoint sets of required direct pins on each branch.
        charged=[0,0]
        if cofactor=='unique':
            for side,cols in enumerate(branches):
                unique=0
                masks=[]
                for i,(a,b) in enumerate(zip(cols,branches[1-side])):
                    if a not in (0,half) and b not in (0,half):continue
                    if a in basis(n-1)[2] or any(l!=i and c in (a,half^a) for l,c in enumerate(cols)):
                        unique|=a^b
                    else:masks.append(a^b)
                live=changed & ~unique
                if live:
                    charged[side]=1+int(all(live & ~m for m in masks))

        def uncovered(side):
            same,off=branches[side],branches[1-side]
            free=basis(n-1)[2]
            active=changed & ~direct
            if cofactor in ('pin','unique'):
                active=changed
                for i,(a,b) in enumerate(zip(same,off)):
                    if b in (0,half) or (a in (0,half) and
                        (b in free or any(k!=i and v in (b,half^b) for k,v in enumerate(off)))):
                        active &= ~(a^b)
            missing=active
            for i,(a,b) in enumerate(zip(same,off)):
                if not ((a^b)&missing):continue
                if a & active and ~a & active:continue
                # Orient the target as ~h & z. On the off branch z
                # must equal the target. A hidden z costs an extra gate.
                neg=half if a & active else 0
                y,z=a^neg,b^neg
                if (z in free and not y & ~z) or any(
                    k!=i and ((v==z and not y & ~same[k]) or
                              (v==half^z and not y & same[k]))
                    for k,v in enumerate(off)):
                    missing &= ~(a^b)
            return bool(missing)
        double=(mandatory or max(charged)==2) and all(map(uncovered,(0,1)))
        if cofactor=='unique':mandatory=tuple(bool(mandatory or x) for x in charged)
        return [normalize(n-1,b) for b in branches],mandatory,int(double),count
    if cofactor=='polar':
        # If only one hidden child h exists, h is forced to zero
        # on one entire branch. On live pairs h must toggle.
        def survives(side):
            live=changed & ~direct
            while live:
                before=live
                for pair in directions:
                    u=pair[side]
                    if not (u & live and ~u & live):
                        live &= ~(pair[0]^pair[1])
                if live==before:return True
            return False
        return [normalize(n-1,b) for b in branches],mandatory,int(all(map(survives,(0,1)))),count
    live=changed
    while live:
        before=live
        if cofactor:
            for u,v in directions:
                if not (u & live and ~u & live and v & live and ~v & live):
                    live &= ~(u ^ v)
            if live==before:break
            continue
        for down,up in directions:
            if not (down & live and up & live):
                live &= ~(down | up)
        if live==before:
            break
    extra=int(bool(live))
    return [normalize(n-1,b) for b in branches],mandatory,extra,count


def search(n,rows,width=18):
    # A witness where direct target gates do not change forces a hidden child.
    # Every restriction deletes this child. Keep a beam of distinct cofactors.
    beam=[(rows,[])]
    best=[]
    for k in range(n,1,-1):
        seen={}
        for state,path in beam:
            for j in range(k):
                sub,forced,_,_=split(k,state,j)
                if not forced:
                    continue
                for bit,branch in enumerate(sub):
                    if branch not in seen:
                        seen[branch]=path+[(j,bit)]
        if not seen:
            break
        beam=sorted(seen.items(),key=lambda item:-len(item[0]))[:width]
        best=beam[0][1]
    return best


def load(n):
    labels=Path(f"models/dyck/oracle{n+1}.txt").read_text().splitlines()
    assert len(labels)==1<<n
    def oracle(bits):
        row=labels[sum(b<<i for i,b in enumerate(bits))]
        return [int(c==label) for c in row for label in "PT"]
    return normalize(n,truth(n,oracle))


def check(n,rows,path):
    active=list(range(n))
    records=[]
    for j,bit in path:
        branches,forced,extra,count=split(n,rows,j)
        assert forced and bit in (0,1)
        records.append(dict(variable=active[j],bit=bit,nonfree_targets=len(rows),affected=count))
        active[j]=active[-1]
        active.pop()
        rows=branches[bit]
        n-=1
    return records

if __name__=="__main__":
    for n in (7,15):
        rows=load(n)
        path=search(n,rows)
        certificate=check(n,rows,path)
        data=dict(targets=len(rows),hidden=len(path),lower=len(rows)+len(path),steps=certificate)
        Path(f"results/dyck{n+1}/hidden.json").write_text(json.dumps(data,indent=2))
        print(data,flush=True)


def adaptive(n,rows,levels=5):
    """Require both cofactor certificates when the controlling polarity is unknown."""
    # Commit to the highest eligible axis to keep the proof search bounded.
    # When the rule stops applying, finish with the original one-gate beam.
    for j in reversed(range(n if levels else 0)):
        branches,forced,extra,_=split(n,rows,j)
        if extra:
            assert forced
            children=[adaptive(n-1,branch,levels-1) for branch in branches]
            bound=2+min(x[0] for x in children)
            return bound,{"variable":j,"children":[x[1] for x in children]}
    path=search(n,rows,width=64)
    return len(path),{"path":path}


if __name__=="__main__":
    for n in (7,15):
        rows=load(n)
        count,proof=adaptive(n,rows)
        data=dict(targets=len(rows),hidden=count,lower=len(rows)+count,proof=proof)
        Path(f"results/dyck{n+1}/adaptive.json").write_text(json.dumps(data,indent=2))
        print(n,count,data["lower"],flush=True)
