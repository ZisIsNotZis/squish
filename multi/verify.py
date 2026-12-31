#!/usr/bin/env python3
"""Exhaustively compare every output of two combinational AAGs."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import aig

def output_tables(path):
    g,outs=aig.read(path); mask,columns=aig.tables(len(g.inputs)); vals=[0,*columns]
    for a,b in g.nodes: vals.append((vals[a//2]^(mask if a&1 else 0)) & (vals[b//2]^(mask if b&1 else 0)))
    return len(g.inputs),[vals[x//2]^(mask if x&1 else 0) for x in outs],len(g.nodes)

def main(a,b):
    na,ta,ga=output_tables(a); nb,tb,gb=output_tables(b)
    if na!=nb or len(ta)!=len(tb): raise SystemExit('interface mismatch')
    bad=[]
    for i,(x,y) in enumerate(zip(ta,tb)):
        d=x^y
        if d: bad.append({'output':i,'mismatches':d.bit_count(),'first_input':(d&-d).bit_length()-1})
    result={'reference':a,'candidate':b,'inputs':na,'outputs':len(ta),'assignments':1<<na,'reference_ands':ga,'candidate_ands':gb,'equivalent':not bad,'mismatching_outputs':bad}
    print(json.dumps(result,indent=2))
    if bad: raise SystemExit(1)
if __name__=='__main__': main(sys.argv[1],sys.argv[2])
