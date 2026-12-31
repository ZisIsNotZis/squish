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
    all_binate=True
    for k in range(len(subset)):
        comparison={(r[k],s[k]) for r,s in zip(a,b)}
        if not ((True,False) in comparison or (False,True) in comparison):
            continue
        if not {(True,False),(False,True)}<=comparison:
            all_binate=False
        if len({u for u,v in comparison})==1 or len({v for u,v in comparison})==1:
            possible.add(k)
    if not any(r!=s and all(r[k]==s[k] for k in possible) for r,s in zip(a,b)):
        raise ValueError("direct target gates might suffice")
    return all_binate


def validate(rows,node):
    if "path" in node:
        for j,b in node["path"]:
            if b not in (0,1):
                raise ValueError("invalid restriction")
            inspect(rows,j)
            rows=restrict(rows,j)[b]
        return len(node["path"])
    j=node["variable"]
    if not inspect(rows,j) or len(node["children"])!=2:
        raise ValueError("two-gate step not justified")
    return 2+min(validate(c,t) for c,t in zip(restrict(rows,j),node["children"]))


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
