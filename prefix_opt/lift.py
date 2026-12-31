"""Try every insertion of a single f-dependent AND into a 14-gate cofactor."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from aig import read,Graph,verify,tables

def lift(path):
    g,outs=read(path)
    m,x=tables(5)
    labels=Path('models/dyck/oracle8.txt').read_text().splitlines()
    wanted=[sum((r[i]==c)<<j for j,r in enumerate(labels[:32])) for i in range(6) for c in 'PT']
    for u in range(1,20):
        pins=[v for pair in g.nodes for v in pair]+outs
        slots=[j for j,v in enumerate(pins) if v//2==u]
        for phase in (0,1):
            for s in range(1,1<<len(slots)):
                cut={p for j,p in enumerate(slots) if s>>j&1}
                v=[0,*x]
                def get(j):
                    wire=pins[j]
                    b=phase*m if j in cut else v[wire//2]
                    return b^(m if wire&1 else 0)
                for i in range(len(g.nodes)):v.append(get(2*i)&get(2*i+1))
                if [get(j) for j in range(28,40)]==wanted:
                    return u,phase,cut
if __name__=='__main__':print(lift('prefix_opt/closed/k6.aag'))
