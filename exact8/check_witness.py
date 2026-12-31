"""Map an existing circuit into the complete synthesis encoding as a positive test."""
from aig import read,tables


def constrain(path,k,targets,choices,pool,add):
    g,outs=read(path)
    n=len(g.inputs)
    mask,signals=tables(n)
    values=[0,*signals]
    index={i+1:(i-n,0) for i in range(n)}
    helper=len(targets)
    used=set()
    for node,(a,b) in enumerate(g.nodes,n+1):
        v=(values[a//2]^(mask if a&1 else 0))&(values[b//2]^(mask if b&1 else 0))
        values.append(v)
        rep=min(v,v^mask)
        if rep in targets:
            i=targets.index(rep)
            phase=int(v!=rep)
            add(pool.id(("phase",i))*(1 if phase else -1))
        else:
            i,phase=helper,0
            helper+=1
        if i in used:
            raise ValueError("duplicate semantic gate")
        used.add(i)
        args=sorted((index[x//2][0],index[x//2][1]^(x&1)) for x in (a,b))
        for side,key in enumerate(args):
            add(choices[i,side][key])
        index[node]=i,phase
    if used!=set(range(len(targets)+k)):
        raise ValueError(used)
