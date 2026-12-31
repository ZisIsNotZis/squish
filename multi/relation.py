"""Exact two-output relation synthesis using jointly observable label constraints."""
from collections import defaultdict
from itertools import combinations,product
from pathlib import Path
import sys,json,time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from aig import Graph,read,tables,verify,sweep
from multi import cut_for
from bench import truth

def canon(t):
    return min(t,255^t)

def library(depth):
    paths={frozenset([0,15,51,85]):[]}
    result=[]
    for d in range(depth+1):
        nextpaths={}
        for state,path in paths.items():
            result.append((sum(1<<x for x in state),path))
            if d==depth:
                continue
            for i,j in combinations(sorted(state),2):
                for f,h in product((0,255),repeat=2):
                    val=(i^f)&(j^h)
                    key=canon(val)
                    if key in state:
                        continue
                    new=state|{key}
                    if new not in nextpaths:
                        nextpaths[new]=path+[(i,j,int(bool(f)),int(bool(h)),key,int(key!=val))]
        paths=nextpaths
    return result

def eval_graph(g,outs,override):
    mask,x=tables(len(g.inputs))
    val=[0,*x]
    def lit(t):
        return val[t//2]^(mask if t&1 else 0)
    for i,(a,b) in enumerate(g.nodes,len(x)+1):
        val.append(override[i] if i in override else lit(a)&lit(b))
    return val,[lit(x) for x in outs]


def relation(g,outs,leaves,roots,values,expected):
    mask,_=tables(len(g.inputs))
    cubes=[]
    for i in range(8):
        r=mask
        for j,v in enumerate(leaves):
            r &= values[v]^(0 if i>>j&1 else mask)
        cubes.append(r)
    legal=[]
    for k in range(4):
        _,new=eval_graph(g,outs,{v:mask if k>>i&1 else 0 for i,v in enumerate(roots)})
        diff=0
        for a,b in zip(expected,new):
            diff|=a^b
        legal.append(sum(1<<i for i,c in enumerate(cubes) if not c&diff))
    return legal


def choose(legal,lib):
    # Project the relation onto pairs of signed, 8-bit truth functions.
    matches=defaultdict(dict)
    for a in range(256):
        can0=(legal[0]&~a)|(legal[1]&a)
        can1=(legal[2]&~a)|(legal[3]&a)
        if can0|can1!=255:
            continue
        free=can0&can1
        subset=free
        while True:
            b=(255^can0)|subset
            matches[canon(a)][canon(b)]=(a,b)
            if not subset:
                break
            subset=(subset-1)&free
    allowed={a:sum(1<<b for b in bs) for a,bs in matches.items()}
    first=sum(1<<a for a in matches)
    for available,path in lib:
        candidate=available&first
        while candidate:
            v=candidate&-candidate
            candidate^=v
            a=v.bit_length()-1
            second=available&allowed[a]
            if second:
                b=(second&-second).bit_length()-1
                return path,matches[a][b]
    return None


def change(g,outs,leaves,roots,solution):
    path,targets=solution
    h=Graph(len(g.inputs))
    remap=[0,*h.inputs]
    def wire(t):
        return remap[t//2]^(t&1)
    for i,(a,b) in enumerate(g.nodes,len(h.inputs)+1):
        if i==roots[0]:
            wires={0:0,85:remap[leaves[0]]^1,51:remap[leaves[1]]^1,15:remap[leaves[2]]^1}
            for j,k,s,t,code,p in path:
                wires[code]=h.and_(wires[j]^s,wires[k]^t)^p
            replace={r:wires[canon(t)]^int(canon(t)!=t) for r,t in zip(roots,targets)}
        if i in roots:
            remap.append(replace[i])
        else:
            remap.append(h.and_(wire(a),wire(b)))
    return sweep(h,[wire(t) for t in outs])


def cut_groups(g,all_cuts):
    n=len(g.inputs)
    groups=defaultdict(list)
    family=[{frozenset()}]+[{frozenset([j])} for j in range(1,n+1)]
    for i,(a,b) in enumerate(g.nodes,n+1):
        if not all_cuts:
            leaves,_=cut_for(i,g.nodes,n)
            if len(leaves)==3:
                groups[leaves].append(i)
            continue
        cuts={frozenset([i])}
        for p in family[a//2]:
            for q in family[b//2]:
                u=p|q
                if len(u)<=3:
                    cuts.add(u)
        family.append(cuts)
        for cut in sorted(tuple(sorted(c)) for c in cuts if len(c)==3):
            groups[cut].append(i)
    return groups


def run(src,directory,depth=4,all_cuts=False):
    directory.mkdir(parents=True,exist_ok=True)
    g,outs=read(src)
    n=len(g.inputs)
    rows=Path(f"models/dyck/oracle{n+1}.txt").read_text().splitlines()
    expected=truth(n,lambda bits:[int(c==s) for c in rows[sum(b<<i for i,b in enumerate(bits))] for s in "PT"])
    lib=library(depth)
    report=[]
    for round_id in range(50):
        start=time.perf_counter()
        values,current=eval_graph(g,outs,{})
        if current!=expected:
            raise ValueError("input mismatch")
        groups=cut_groups(g,all_cuts)
        best=len(g.nodes)
        trials=[]
        for leaves,group in groups.items():
            for roots in combinations(group,2):
                legal=relation(g,outs,leaves,roots,values,expected)
                sol=choose(legal,lib)
                info=dict(leaves=leaves,roots=roots,allowed=legal)
                trials.append(info)
                if sol is None:
                    continue
                h,ys=change(g,outs,leaves,roots,sol)
                if eval_graph(h,ys,{})[1]!=expected:
                    raise ValueError(info)
                info.update(minimum=len(sol[0]),targets=sol[1],global_size=len(h.nodes))
                if len(h.nodes)<best:
                    best=len(h.nodes)
                    winner=h,ys
        entry=dict(round=round_id,source=str(src),before=len(g.nodes),best=best,library_states=len(lib),max_gates=depth,
                   seconds=time.perf_counter()-start,trials=trials)
        report.append(entry)
        (directory/"report.json").write_text(json.dumps(report,indent=2))
        print(directory,round_id,len(trials),best,flush=True)
        if best==len(g.nodes):
            break
        g,outs=winner
        src=directory/f"round{round_id}.aag"
        g.write(src,outs)
        if verify(src,n,expected)["mismatches"]:
            raise ValueError(src)

if __name__=="__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]),all_cuts="--all" in sys.argv)
