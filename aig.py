"""Combinational AIG. A literal is twice the variable number plus polarity."""
from pathlib import Path


class Graph:
    def __init__(self, n, share=True):
        self.inputs = list(range(2, 2*n+1, 2))
        self.nodes = []
        self.cache = {} if share else None

    def and_(self, a, b):
        a, b = sorted((a, b), reverse=True)
        if self.cache is not None:
            if not b or a == b ^ 1:
                return 0
            if b == 1 or a == b:
                return a
            if (a,b) in self.cache:
                return self.cache[a,b]
        self.nodes.append((a,b))
        lit = 2*(len(self.inputs)+len(self.nodes))
        if self.cache is not None:
            self.cache[a,b] = lit
        return lit

    def or_(self,a,b):
        return self.and_(a^1,b^1)^1

    def xor(self,a,b):
        return self.mux(a,b^1,b)

    def mux(self,s,t,f):
        return self.or_(self.and_(s,t), self.and_(s^1,f))

    def write(self,path,outputs):
        n, m = len(self.inputs), len(self.nodes)
        with Path(path).open("w") as f:
            print("aag", n+m,n,0,len(outputs),m,file=f)
            for x in self.inputs + outputs:
                print(x,file=f)
            for i,(a,b) in enumerate(self.nodes,n+1):
                print(2*i,a,b,file=f)


def read(path):
    with Path(path).open() as f:
        tag,*args = next(f).split()
        m,n,l,k,r = map(int,args)
        if tag != "aag" or l or m != n+r:
            raise ValueError("Expected dense combinational ASCII AIGER")
        g = Graph(n, False)
        if [int(next(f)) for _ in range(n)] != g.inputs:
            raise ValueError("Input order")
        outs = [int(next(f)) for _ in range(k)]
        for i in range(n+1,m+1):
            y,a,b = map(int,next(f).split())
            if y != 2*i or min(a,b)<0 or max(a,b)>=y:
                raise ValueError("Non-topological gate")
            g.nodes.append((a,b))
        if min(outs)<0 or max(outs)>2*m+1:
            raise ValueError("Invalid output")
        return g,outs


def tables(n):
    mask = (1 << (1<<n))-1
    return mask, [mask//((1<<(1<<i))+1) << (1<<i) for i in range(n)]


def verify(path,n,expected):
    g,outs = read(path)
    if len(g.inputs)!=n or len(outs)!=len(expected):
        raise ValueError("Interface changed")
    mask,inputs = tables(n)
    vals = [0,*inputs]
    depth = [0]*(n+1)
    uses = [0]*(n+1+len(g.nodes))
    for a,b in g.nodes:
        uses[a//2] += 1
        uses[b//2] += 1
    for x in outs:
        uses[x//2] += 1
    def val(x):
        return vals[x//2] ^ (mask if x&1 else 0)
    for a,b in g.nodes:
        vals.append(val(a)&val(b))
        depth.append(1+max(depth[a//2],depth[b//2]))
        for t in (a//2,b//2):
            uses[t] -= 1
            if not uses[t]:
                vals[t] = None
    diff = 0
    for x,want in zip(outs,expected):
        diff |= val(x)^want
    witness = (diff&-diff).bit_length()-1 if diff else None
    return dict(ands=len(g.nodes),depth=max(depth[x//2] for x in outs),
                assignments=1<<n, mismatches=diff.bit_count(), first=witness)


def bdd(n,expected,order):
    """Shannon decomposition with complemented edges and multi-root sharing."""
    if sorted(order)!=list(range(n)):
        raise ValueError(order)
    g = Graph(n)
    cache = {}
    mask_all,columns = tables(n)
    def rec(tt,level):
        k = n-level
        mask = (1<<(1<<k))-1
        if tt == 0 or tt == mask:
            return int(bool(tt))
        if tt&1:
            return rec(tt^mask,level)^1
        if (tt,level) in cache:
            return cache[tt,level]
        w = 1<<(k-1)
        low = rec(tt&((1<<w)-1),level+1)
        high = rec(tt>>w,level+1)
        y = low if low==high else g.mux(g.inputs[order[level]],high,low)
        cache[tt,level] = y
        return y
    # Swap truth-table dimensions in parallel using bit masks.
    axes = list(range(n))
    swaps = []
    for i,j in enumerate(reversed(order)):
        k = axes.index(j)
        if i!=k:
            lanes = columns[i] & (mask_all ^ columns[k])
            swaps.append((lanes,(1<<k)-(1<<i)))
            axes[i],axes[k] = axes[k],axes[i]
    def permute(tt):
        for lanes,shift in swaps:
            diff = (tt^(tt>>shift)) & lanes
            tt ^= diff^(diff<<shift)
        return tt
    return g,[rec(permute(tt),0) for tt in expected]


def sweep(g,outputs,functional=False):
    """Drop unreachable gates. Optionally merge exact full-domain truth tables."""
    n = len(g.inputs)
    redirects = list(range(0,2*n+1,2))
    if functional:
        mask,tt = tables(n)
        values = [0,*tt]
        reps = {v:2*i for i,v in enumerate(values)}
        def get(x):
            return values[x//2] ^ (mask if x&1 else 0)
    for i,(a,b) in enumerate(g.nodes,n+1):
        lit = 2*i
        if functional:
            y = get(a)&get(b)
            values.append(y)
            if y^mask in reps:
                lit = reps[y^mask]^1
            else:
                lit = reps.setdefault(y,lit)
        redirects.append(lit)
    def redirect(x):
        return redirects[x//2]^(x&1)
    needed = {redirect(x)//2 for x in outputs}
    for i in range(len(g.nodes)+n,n,-1):
        if i in needed:
            needed.update(redirect(x)//2 for x in g.nodes[i-n-1])
    result = Graph(n,False)
    index = list(range(0,2*n+1,2))
    def remap(x):
        x = redirect(x)
        return index[x//2]^(x&1)
    for i,(a,b) in enumerate(g.nodes,n+1):
        index.append(result.and_(remap(a),remap(b)) if i in needed else None)
    return result,[remap(x) for x in outputs]
