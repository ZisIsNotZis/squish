# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["python-sat==1.8.dev24"]
# ///
"""Bounded multi-output exact synthesis of the trained Dyck-1 label vector."""
from pathlib import Path
import sys,time,json,itertools,resource,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pysat.formula import IDPool
from pysat.card import CardEnc,EncType
from pysat.solvers import Solver
from aig import Graph,tables,sweep,verify
from bench import truth

N=7
MASK,X=tables(N)
ROOT=Path("exact8")
def polar(t):
    return min(t,t^MASK)
def oracle():
    rows=Path("models/dyck/oracle8.txt").read_text().splitlines()
    return truth(N,lambda xs:[int(c==s) for c in rows[sum(v<<i for i,v in enumerate(xs))] for s in "PT"])


def solve(k,limit,backend,witness=None,cuts=False,proof=False,subsetcuts=False):
    start=time.perf_counter()
    tt=oracle()
    targets=sorted({polar(t) for t in tt}-{0,*map(polar,X)})
    m=len(targets)
    # Gates 0..m-1 are the target representatives. Every other gate is hidden.
    # Source ids -N..-1 denote primary inputs. Free output polarity is explicit.
    known=dict(enumerate(targets))
    known.update({i-N:x for i,x in enumerate(X)})
    nodes=range(m+k)
    pool=IDPool()
    solver=Solver(name=backend,with_proof=proof)
    if proof:
        import os,subprocess,shutil
        proofdir=Path("_private/drat")
        proofdir.mkdir(exist_ok=True,parents=True)
        raw=proofdir/f"k{k}.drat"
        dimacs=proofdir/f"k{k}.cnf"
        stream=os.dup(solver.solver.prfile.fileno())
        clauses=[]
        send=solver.add_clause
        def save(clause):
            clauses.append(" ".join(map(str,clause))+" 0\n")
            send(clause)
        solver.add_clause=save
    t=pool.id("true")
    solver.add_clause([t])
    def add(*clause):
        if t not in clause:
            solver.add_clause([x for x in clause if x!=-t])
    def choose(items):
        add(*items)
        for clause in CardEnc.atmost(items,bound=1,vpool=pool,encoding=EncType.seqcounter).clauses:
            add(*clause)
    def before(i,j):
        if i<j:
            return pool.id(("order",i,j))
        return -pool.id(("order",j,i))
    for a,b,c in itertools.combinations(nodes,3):
        add(-before(a,b),-before(b,c),before(a,c))
        add(before(a,b),before(b,c),-before(a,c))
    for i in range(m,m+k-1):
        add(before(i,i+1))
    def value(i,x):
        if i in known:
            return t if known[i]>>x&1 else -t
        return pool.id(("bit",i,x))
    choices={}
    used=[[] for _ in nodes]
    for i in nodes:
        # Either sign of any earlier signal is legal. Output references denote
        # the known positive truth function, regardless of its gate polarity.
        domain=[j for j in range(-N,m+k) if i!=j and not (i>=m and j>=i)]
        can={}
        for side in (0,1):
            options={}
            for j in domain:
                for sign in (0,1):
                    if (side==0 and j==max(domain)) or (side==1 and j==min(domain)):
                        continue
                    s=pool.id(("select",i,side,j,sign))
                    options[j,sign]=s
                    if j>=0:
                        add(-s,before(j,i))
                        used[j].append(s)
                    if i<m and j in known:
                        v=known[j]^(MASK if sign else 0)
                        for phase in (0,1):
                            want=targets[i]^(MASK if phase else 0)
                            if want&~v:
                                p=pool.id(("phase",i))
                                add(-s,-p if phase else p)
                    for x in range(1<<N):
                        pin=pool.id(("pin",i,side,x))
                        source=value(j,x)*(-1 if sign else 1)
                        add(-s,-source,pin)
                        add(-s,source,-pin)
            choose(list(options.values()))
            choices[i,side]=options
        for (a,sa),u in choices[i,0].items():
            for (b,sb),v in choices[i,1].items():
                if a>=b:
                    add(-u,-v)
        for x in range(1<<N):
            a,b=[pool.id(("pin",i,side,x)) for side in (0,1)]
            out=value(i,x) if i>=m else pool.id(("phase",i))*(-1 if targets[i]>>x&1 else 1)
            add(-out,a)
            add(-out,b)
            add(out,-a,-b)
    # In a minimum-size DAG every helper has a fanout. Thus UNSAT is combined
    # with all smaller budgets, never interpreted as nonexistence below k alone.
    for i in range(m,m+k):
        add(*used[i])
    if cuts:
        # For a primary-variable restriction, removing every direct helper
        # cannot leave fewer hidden gates than the cofactor lower bound.
        from hidden import split,adaptive
        for axis in range(N):
            sub,required,_,_=split(N,targets,axis)
            lo=max(adaptive(N-1,r)[0] for r in sub)
            direct=[]
            for i in range(m,m+k):
                for side in (0,1):
                    for sign in (0,1):
                        u=choices[i,side].get((axis-N,sign))
                        if u:
                            direct.append(u)
            if required:
                add(*direct)
            if k-lo<len(direct):
                for clause in CardEnc.atmost(direct,bound=k-lo,vpool=pool,encoding=EncType.seqcounter).clauses:
                    add(*clause)
        # A globally minimal gate cannot be unused or directly absorbed by
        # its only successor. Forbid a child AND taking h and one of its pins
        # if it is h's only user. The absorption identity covers both phases.
        for i in range(m,m+k):
            for side in (0,1):
                for (j,sign),u in choices[i,side].items():
                    for child in nodes:
                        if child==i:
                            continue
                        for slot in (0,1):
                            for polarity in (0,1):
                                h=choices[child,slot].get((i,polarity))
                                if not h:
                                    continue
                                for phase in (0,1):
                                    same=choices[child,1-slot].get((j,phase))
                                    if same:
                                        add(-u,-h,-same,*(v for v in used[i] if v!=h))
    if subsetcuts:
        # If a hidden gate directly consumes any variable in S, fixing all
        # variables in S makes that AND constant or a copy of its other pin.
        # Delete every such hidden gate, then the cofactor circuit needs at
        # least adaptive() further hidden gates. Count hit gates, not pins.
        from hidden import adaptive,normalize
        for width in (2,3):
            for axes in itertools.combinations(range(N),width):
                lows=[]
                for assignment in itertools.product((0,1),repeat=width):
                    fixed=dict(zip(axes,assignment))
                    rest=[j for j in range(N) if j not in fixed]
                    cofactor=[]
                    for target in targets:
                        table=0
                        for y in range(1<<len(rest)):
                            x=0
                            for j in range(N):
                                bit=fixed[j] if j in fixed else ((y>>rest.index(j))&1)
                                x |= bit<<j
                            table |= ((target>>x)&1)<<y
                        cofactor.append(table)
                    lows.append(adaptive(N-width,normalize(N-width,cofactor))[0])
                lo=max(lows)
                hit_gates=[]
                for i in range(m,m+k):
                    sels=[]
                    for axis in axes:
                        for side in (0,1):
                            for sign in (0,1):
                                sel=choices[i,side].get((axis-N,sign))
                                if sel:
                                    sels.append(sel)
                    if sels:
                        hit=pool.id(("subset-hit",i,axes))
                        for sel in sels:
                            add(-sel,hit)
                        add(-hit,*sels)
                        hit_gates.append(hit)
                if k-lo<len(hit_gates):
                    for clause in CardEnc.atmost(hit_gates,bound=k-lo,vpool=pool,encoding=EncType.seqcounter).clauses:
                        add(*clause)
    if witness:
        from check_witness import constrain
        constrain(witness,k,targets,choices,pool,add)
    if limit:
        solver.conf_budget(limit)
    print(k,pool.top,solver.nof_clauses(),flush=True)
    ans=solver.solve_limited() if limit else solver.solve()
    record=dict(hidden=k,total=m+k,targets=m,status={True:"SAT",False:"UNSAT",None:"UNKNOWN"}[ans],
                witness=witness,cuts=cuts,subsetcuts=subsetcuts,backend=backend,limit=limit,
                variables=pool.top,clauses=solver.nof_clauses(),solver_stats=solver.accum_stats(),
                seconds=time.perf_counter()-start,peak_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    if ans:
        model=set(solver.get_model())
        g=Graph(N)
        wires={j-N:x for j,x in enumerate(g.inputs)}
        def wire(i):
            if i in wires:
                return wires[i]
            inputs=[]
            for side in (0,1):
                [(j,s)]=[pair for pair,u in choices[i,side].items() if u in model]
                inputs.append(wire(j)^s)
            wires[i]=g.and_(*inputs)^int(i<m and pool.id(("phase",i)) in model)
            return wires[i]
        mapping={0:0,**{z:wire(i) for i,z in known.items()}}
        def get(z):
            return mapping[z] if z in mapping else mapping[z^MASK]^1
        g,outs=sweep(g,[get(z) for z in tt])
        dst=ROOT/f"k{k}.aag"
        g.write(dst,outs)
        record["verified"]=verify(dst,N,tt)
        if record["verified"]["mismatches"]:
            raise ValueError(record)
    if proof:
        # The solver writes through a C FILE* distinct from the Python file object.
        import ctypes
        ctypes.CDLL(None).fflush(None)
    solver.delete()
    if proof:
        dimacs.write_text(f"p cnf {pool.top} {len(clauses)}\n"+"".join(clauses))
        with os.fdopen(stream,"rb") as f,raw.open("wb") as out:
            f.seek(0)
            shutil.copyfileobj(f,out)
        if ans is False:
            trimmed=proofdir/f"k{k}.trim"
            log=subprocess.run([str(proofdir/"check"),str(dimacs),str(raw),"-i","-l",str(trimmed),"-C"],capture_output=True)
            (ROOT/f"k{k}.check").write_bytes(b"\n".join(line.rstrip() for line in (log.stdout+log.stderr).splitlines() if line.strip())+b"\n")
            if log.returncode or b"s VERIFIED" not in log.stdout:
                raise ValueError(log.stdout[-900:])
            record["drat_verified"]=True
            record["cnf_digest"]=hashlib.sha256(dimacs.read_bytes()).hexdigest()
            record["trim_digest"]=hashlib.sha256(trimmed.read_bytes()).hexdigest()
    print(record,flush=True)
    (ROOT/f"k{k}_{backend}_{limit}{'_cuts' if cuts else ''}{'_subsets' if subsetcuts else ''}{'_proof' if proof else ''}.json").write_text(json.dumps(record,indent=2))

if __name__=="__main__":
    if sys.argv[1]=="test":
        solve(10,0,"cadical195","results/dyck8/round0_compress.aag")
    elif sys.argv[1]=="proof":
        for k in map(int,sys.argv[3:]):
            solve(k,int(sys.argv[2]),"cadical195",proof=True)
    elif sys.argv[1]=="prefix":
        solve(9,0,"cadical195","exact8/prefix.aag",True)
    else:
        mode=sys.argv[1]
        for k in map(int,sys.argv[3:]):
            solve(k,int(sys.argv[2]),mode.removesuffix("-cuts").removesuffix("-subsets"),cuts=mode.endswith("-cuts"),subsetcuts=mode.endswith("-subsets"))
