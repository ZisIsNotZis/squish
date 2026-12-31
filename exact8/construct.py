"""Factor the parity-specific Dyck prefix states for seven bracket bits."""
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from aig import Graph,verify
from synthesize import oracle


def build():
    net=Graph(7)
    a,b,c,d,e,f,g=net.inputs
    both,either=net.and_,net.or_
    p1=a^1
    p2,t2=both(p1,b^1),both(p1,b)
    p3=both(p1,both(b,c)^1)
    high3=both(p2,c^1)
    t4=both(p3,both(high3^1,d))
    p4=both(p3,t4^1)
    reopen=both(t4,e^1)
    p5=either(p4,reopen)
    high4=both(high3,d^1)
    middle4=both(p4,high4^1)
    low5=either(reopen,both(middle4,e))
    t6=both(low5,f)
    p6=both(p5,t6^1)
    p7=either(p6,both(t6,g^1))
    dst=Path("exact8/prefix.aag")
    net.write(dst,[p1,0,p2,t2,p3,0,p4,t4,p5,0,p6,t6,p7,0])
    check=verify(dst,7,oracle())
    dst.with_suffix(".json").write_text(json.dumps(check,indent=2))
    print(check)
    if check["mismatches"]:
        raise ValueError(check)

if __name__=="__main__":
    build()
