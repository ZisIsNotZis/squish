"""Only one pin may read f in a 15-gate solution. Partition on that pin."""
from pathlib import Path
import sys,itertools,tempfile,contextlib,subprocess,json,gzip
import run
from run import s,ROOT,prefix,tables

def constrain(case,k,targets,choices,pool,add):
    # Outputs 0..m-1 are canonical truth tables. The only target that can
    # vanish for f=0 is T6. The unsplit helper case imposes no rank.
    m=len(targets)
    low=prefix(6)[11]>>32
    pins=[]
    for (i,side),opts in choices.items():
        for (src,inv),v in opts.items():
            if src!=-1:continue
            if inv or (i<m)!=(case=='target'):
                add(-v)
                continue
            pins.append(v)
            # w must be true on every pair that changes when f toggles.
            for x in range(32):
                if low>>x&1:
                    for row in (x,x+32):add(-v,pool.id(('pin',i,1-side,row)))
            # Every predecessor of this gate is independent of f.
            for j in range(m,m+k):
                if i==j:continue
                before=pool.id(('order',min(i,j),max(i,j)))*(1 if j<i else -1)
                for x in range(32):
                    a,b=[pool.id(('bit',j,r)) for r in (x,x+32)]
                    add(-v,-before,-a,b)
                    add(-v,-before,a,-b)
    if case.startswith('rank'):
        h=m+int(case[4:])
        add(*(v for (i,side),opts in choices.items() if i==h
              for (src,inv),v in opts.items() if src==-1 and not inv))
        # Schedule every non-descendant before h. Each later node has
        # at least one parent at h or after h.
        def after(i):
            return pool.id(('order',min(i,h),max(i,h)))*(1 if i>h else -1)
        for i in range(m+k):
            if i==h:continue
            incoming=[]
            for side in (0,1):
                for (j,phase),u in choices[i,side].items():
                    if j<0:continue
                    if j==h:
                        incoming.append(u)
                    else:
                        v=pool.id(('downstream',i,side,j,phase))
                        add(-v,u)
                        add(-v,after(j))
                        incoming.append(v)
            add(-after(i),*incoming)
            if i<m and targets[i]>>32 != (targets[i]&0xffffffff):
                add(after(i))
    add(*pins)
    for a,b in itertools.combinations(pins,2):add(-a,-b)

if __name__=='__main__':
    case=sys.argv[1]
    assert case in ('target','helper') or case in [f'rank{i}' for i in range(7)]
    sys.modules['check_witness']=sys.modules[__name__]
    s.N=6
    s.MASK,s.X=tables(6)
    s.oracle=lambda:prefix(6)
    out=ROOT/case
    out.mkdir(exist_ok=True)
    s.ROOT=out
    with tempfile.TemporaryDirectory() as work,contextlib.chdir(work):
        drat=Path('_private/drat')
        drat.mkdir(parents=True)
        subprocess.run(['gcc','-O2',ROOT.parent/'exact8/checker/drat-trim.c','-o',drat/'check'],check=True)
        s.solve(7,1800000,'cadical195',witness=case,proof=True)
        for ext in ('cnf','trim'):
            f=drat/f'k7.{ext}'
            if f.exists():(out/(f.name+'.gz')).write_bytes(gzip.compress(f.read_bytes(),mtime=0))
