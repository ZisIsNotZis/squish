"""Independent row-based checker for the restriction trees in adaptive.json."""
from pathlib import Path
import json


def targets(rows):
    n=len(rows).bit_length()-1
    if len(rows)!=1<<n:
        raise ValueError("domain")
    def canon(c):
        return tuple(t!=c[0] for t in c)
    free={tuple(False for _ in rows)}
    for j in range(n):
        free.add(tuple(bool((x>>j)&1) for x in range(len(rows))))
    features={canon(c) for c in zip(*rows)}-free
    return sorted(features)


def restrict(rows,j):
    n=len(rows).bit_length()-1
    if not 0<=j<n:
        raise ValueError("variable")
    def idx(x,b):
        # The removed axis is filled by the former last axis.
        if j==n-1:
            return x+(b<<j)
        return (x&~(1<<j))+(b<<j)+(((x>>j)&1)<<(n-1))
    return [[rows[idx(x,b)] for x in range(len(rows)//2)] for b in (0,1)]


def inspect(rows,j):
    subset=targets(rows)
    if not subset:
        raise ValueError("no nonfree outputs")
    a,b=restrict(list(zip(*subset)),j)
    possible=set()
    for k in range(len(subset)):
        comparison={(r[k],s[k]) for r,s in zip(a,b)}
        if not ((True,False) in comparison or (False,True) in comparison):
            continue
        if len({u for u,v in comparison})==1 or len({v for u,v in comparison})==1:
            possible.add(k)
    if not any(r!=s and all(r[k]==s[k] for k in possible) for r,s in zip(a,b)):
        raise ValueError("direct target gates might suffice")
    # To justify two gates, remove paired rows on which a currently unate
    # target changes.  Recompute unateness after each removal: removing rows
    # can make a formerly binate column one-way-changing.
    pairs=list(zip(a,b))
    while pairs:
        changing=[]
        for k in range(len(subset)):
            directions={(r[k],s[k]) for r,s in pairs if r[k]!=s[k]}
            if len(directions)==1:
                changing.append(k)
        if not changing:
            break
        kept=[(r,s) for r,s in pairs if all(r[k]==s[k] for k in changing)]
        if len(kept)==len(pairs):
            break
        pairs=kept
    two_gate=any(r!=s for r,s in pairs)
    return two_gate


def validate(rows,node):
    if not isinstance(node,dict):
        raise ValueError("invalid proof node")
    if set(node)=={"path"}:
        if not isinstance(node["path"],list):
            raise ValueError("invalid path")
        for step in node["path"]:
            if not isinstance(step,list) or len(step)!=2:
                raise ValueError("invalid restriction")
            j,b=step
            if type(j) is not int or type(b) is not int or b not in (0,1):
                raise ValueError("invalid restriction")
            inspect(rows,j)
            rows=restrict(rows,j)[b]
        return len(node["path"])
    if set(node)=={"variable","children"}:
        j=node["variable"]
        if type(j) is not int or not inspect(rows,j):
            raise ValueError("two-gate step not justified")
        if not isinstance(node["children"],list) or len(node["children"])!=2:
            raise ValueError("two-gate step not justified")
        return 2+min(validate(c,t) for c,t in zip(restrict(rows,j),node["children"]))
    raise ValueError("invalid proof node")


def verified_bound(n):
    cert=json.loads(Path(f"results/dyck{n}/adaptive.json").read_text())
    labels=Path(f"models/dyck/oracle{n}.txt").read_text().splitlines()
    if len(labels)!=1<<(n-1) or any(len(line)!=n-1 or set(line)-set("FPT") for line in labels):
        raise ValueError("invalid oracle table")
    rows=[[c==d for c in row for d in "PT"] for row in labels]
    m=len(targets(rows))
    h=validate(rows,cert["proof"])
    if (m,h,m+h)!=(cert["targets"],cert["hidden"],cert["lower"]):
        raise ValueError("certificate totals")
    return m,h,m+h


if __name__=="__main__":
    for n in (8,16):
        print(n,*verified_bound(n))
