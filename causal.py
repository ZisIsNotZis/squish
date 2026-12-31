# /// script
# dependencies = ["z3-solver==4.15.4.0"]
# ///
"""Minimal causal states by equality of all future output words."""
from states import root,tt,ref,ideal,Graph,verify,sweep,abc,SAT,json,time,resource
from exceptions import machine

def run(delta):
    start=time.monotonic()
    data=[a^(b if delta else 0) for a,b in zip(tt,ideal)]
    for i,t in enumerate(data):
        length=1<<(i//2+1)
        if (t>>length)!=(t & ((1<<(32768-length))-1)):
            raise ValueError("non-causal output",i)
    g=Graph(15)
    state=[(0,1)]
    outputs=[]
    profile=[]
    def union(xs):
        xs=list(xs)
        while len(xs)>1:
            xs=[g.or_(a,b) for a,b in zip(xs[::2],xs[1::2])]+(xs[-1:] if len(xs)%2 else [])
        return xs[0] if xs else 0
    for i,x in enumerate(g.inputs):
        buckets={}
        label=[[],[]]
        for prefix,w in state:
            for bit in (0,1):
                p=prefix+(bit<<i)
                branch=g.and_(w,x^int(not bit))
                for j in (0,1):
                    if data[2*i+j]>>p&1: label[j].append(branch)
                key=tuple(tuple((a>>r)&1 for a in data[2*i+2:]) for r in range(p,32768,2**(i+1)))
                buckets.setdefault(key,(p,[]))[1].append(branch)
        outputs.extend(map(union,label))
        state=[(p,union(ws)) for p,ws in buckets.values()]
        profile.append(len(state))
    if delta: outputs=[g.xor(a,b) for a,b in zip(outputs,machine(g))]
    g,outputs=sweep(g,outputs)
    name="causal_delta" if delta else "causal"
    src=root/(name+".aag"); dst=root/(name+"_sat.aag")
    g.write(src,outputs)
    abc(src,dst,SAT)
    checks=[verify(p,15,ref) for p in (src,dst)]
    if any(c["mismatches"] for c in checks): raise ValueError(name)
    result=dict(states=profile,checks=checks,seconds=time.monotonic()-start,peak_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    print(result)
    (root/(name+".json")).write_text(json.dumps(result,indent=2))
for delta in (False,True): run(delta)
