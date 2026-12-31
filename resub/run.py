"""Exact global observability don't cares and exhaustive wire/one-AND alternatives."""
from collections import Counter,defaultdict
from pathlib import Path
import json,time,sys,resource,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from aig import read,Graph,tables,verify,sweep
from bench import truth


def oracle(n):
    seq=Path(f"models/dyck/oracle{n+1}.txt").read_text().splitlines()
    return truth(n,lambda bits:[int(t==s) for t in seq[sum(x<<i for i,x in enumerate(bits))] for s in "PT"])


def attempt(src,dst,budget,expected):
    g,outputs=read(src)
    n=len(g.inputs)
    spare=set()
    if budget>=2:
        padded=Graph(n,False)
        redirect=[0,*padded.inputs]
        for a,b in g.nodes:
            spare.add(padded.and_(0,0)//2)
            redirect.append(padded.and_(redirect[a//2]^(a&1),redirect[b//2]^(b&1)))
        outputs=[redirect[x//2]^(x&1) for x in outputs]
        g=padded
    mask,cols=tables(n)
    vals=[0,mask]
    for c in cols:
        vals.extend([c,mask^c])
    gates={i:inputs for i,inputs in enumerate(g.nodes,n+1)}
    for a,b in g.nodes:
        value=vals[a]&vals[b]
        vals.extend([value,value^mask])
    aliases={}
    rewrites=[]
    stats=Counter()
    def lit(t):
        while t//2 in aliases:
            t=aliases[t//2]^(t&1)
        return t
    def refresh():
        uses=Counter()
        succ=defaultdict(set)
        for t in outputs:
            uses[lit(t)//2]+=1
        for i in reversed(gates):
            if not uses[i]:
                continue
            for a in gates[i]:
                j=lit(a)//2
                uses[j]+=1
                succ[j].add(i)
        for i,(a,b) in gates.items():
            if uses[i]:
                value=vals[lit(a)]&vals[lit(b)]
                vals[2*i:2*i+2]=[value,value^mask]
        return uses,succ
    uses,succ=refresh()
    def care(root):
        queue=[root]
        changed={root}
        for j in queue:
            for k in succ[j]:
                if k not in changed:
                    changed.add(k);queue.append(k)
        flipped={root:vals[2*root+1]}
        def get(t):
            t=lit(t)
            return flipped[t//2]^(mask if t&1 else 0) if t//2 in flipped else vals[t]
        for k in sorted(changed-{root}):
            a,b=gates[k]
            flipped[k]=get(a)&get(b)
        diff=0
        for o in outputs:
            diff|=get(o)^vals[lit(o)]
        return diff
    def lost(root):
        removed=Counter()
        cascade=[root]
        for k in cascade:
            for t in gates[k]:
                j=lit(t)//2
                if j>n:
                    removed[j]+=1
                    if removed[j]==uses[j]:
                        cascade.append(j)
        return set(cascade)
    # Cache the wire polarity bitset at a counterexample. In descending root order
    # all candidate wires are earlier than the current root and remain unchanged.
    rows={}
    try:
        import numpy as np
        width=((1<<n)+7)//8
        bits=np.frombuffer(b"".join(x.to_bytes(width,"little") for x in vals),dtype=np.uint8)
        packed_rows=np.packbits(np.unpackbits(bits.reshape(len(vals),width),axis=1,bitorder="little"),axis=0,bitorder="little").T.copy()
        del bits
    except ImportError:
        packed_rows=None
    def row(index):
        if packed_rows is not None:
            return int.from_bytes(packed_rows[index],"little")
        if index not in rows:
            byte=index//8
            flag=1<<(index%8)
            if not rows:
                packed.extend(v.to_bytes(((1<<n)+7)//8,"little") for v in vals)
            r=0
            for t,word in enumerate(packed):
                if word[byte]&flag:
                    r|=1<<t
            rows[index]=r
        return rows[index]
    packed=[]
    def select(eligible,on,off):
        while eligible:
            bit=eligible&-eligible
            t=bit.bit_length()-1
            bad=on & vals[t^1]
            if bad:
                eligible &= row((bad&-bad).bit_length()-1)
                continue
            bad=off & vals[t]
            if bad:
                eligible &= ~row((bad&-bad).bit_length()-1)
                continue
            yield t
            eligible ^= bit
    for root in reversed(gates):
        if root in spare or not uses[root]:
            continue
        stats["visited"]+=1
        observable=care(root)
        on=observable&vals[2*root]
        off=observable&vals[2*root+1]
        eligible=(1<<(2*root))-1
        cone=lost(root)
        for j in cone:
            eligible &= ~(3<<(2*j))
        # Reusing a wire whose only prior use was removed would reintroduce logic.
        for j in range(n+1,root):
            if not uses[j]:
                eligible &= ~(3<<(2*j))
        replacement=next(select(eligible,on,off),None)
        if replacement is not None:
            aliases[root]=replacement
            record=dict(root=root,wire=replacement)
            stats["wire"]+=1
        elif budget>=1 and len(cone)>1:
            stats["pair_windows"]+=1
            result=None
            for phase,(positive,negative) in enumerate(((on,off),(off,on))):
                for a in select(eligible,positive,0):
                    relevant=negative&vals[a]
                    b=next(select(eligible&((1<<a)-1),positive,relevant),None)
                    if b is not None:
                        result=(a,b,phase)
                        break
                if result is not None:
                    break
            if result is None and budget>=2 and len(cone)>2:
                stats["triple_windows"]+=1
                for phase,(positive,negative) in enumerate(((on,off),(off,on))):
                    tried=set()
                    for a in select(eligible,positive,0):
                        remainder=negative&vals[a]
                        if remainder in tried or remainder==negative:
                            continue
                        tried.add(remainder)
                        for inv,(ones,zeros) in enumerate(((positive,remainder),(remainder,positive))):
                            for b in select(eligible,ones,0):
                                left=zeros&vals[b]
                                if left==zeros:
                                    continue
                                c=next(select(eligible&((1<<b)-1),ones,left),None)
                                if c is not None:
                                    result=(a,b,c,inv,phase)
                                    break
                            if result is not None:
                                break
                        if result is not None or len(tried)>=24:
                            break
                    if result is not None:
                        break
            if result is None:
                continue
            if len(result)==3:
                a,b,phase=result
                gates[root]=(a,b)
            else:
                a,b,c,inv,phase=result
                assert root-1 in spare
                gates[root-1]=(b,c)
                gates[root]=(a,2*(root-1)+inv)
            if phase:
                for k in succ[root]:
                    gates[k]=tuple(lit(t)^int(lit(t)//2==root) for t in gates[k])
                outputs=[lit(t)^int(lit(t)//2==root) for t in outputs]
            record=dict(root=root,pair=result)
            stats["pair" if len(result)==3 else "triple"]+=1
        else:
            continue
        before=sum(bool(uses[j]) for j in gates)
        uses,succ=refresh()
        after=sum(bool(uses[j]) for j in gates)
        if after>=before or [vals[lit(o)] for o in outputs]!=expected:
            raise ValueError((record,before,after))
        rewrites.append(dict(**record,saved=before-after,care=observable.bit_count()))
    h=Graph(n)
    mapping=[0,*h.inputs]
    def remap(x):
        x=lit(x)
        return mapping[x//2]^(x&1)
    for j,(a,b) in gates.items():
        mapping.append(h.and_(remap(a),remap(b)) if uses[j] else 0)
    h,outs=sweep(h,[remap(t) for t in outputs])
    h.write(dst,outs)
    check=verify(dst,n,expected)
    if check["mismatches"]:
        raise ValueError(check)
    return dict(**check,stats=dict(stats),rewrites=rewrites,rows=len(rows))


def run(src,folder,budget):
    folder.mkdir(exist_ok=True,parents=True)
    n=len(read(src)[0].inputs)
    expected=oracle(n)
    results=[]
    best=verify(src,n,expected)
    if best["mismatches"]:
        raise ValueError(best)
    while True:
        dst=folder/f"round{len(results)}.aag"
        start=time.perf_counter()
        info=attempt(src,dst,budget,expected)
        results.append(dict(**info,source=str(src),seconds=time.perf_counter()-start,peak_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
        (folder/"report.json").write_text(json.dumps(results,indent=2))
        print(dst,info["ands"],info["depth"],info["stats"],info["rows"],results[-1]["seconds"],flush=True)
        if info["ands"]>=best["ands"]:
            break
        best,src=info,dst

if __name__=="__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]))
