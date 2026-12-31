#!/usr/bin/env python3
"""Exact bounded multi-output local AIG resynthesis for small shared cuts.

For each 2/3-root group sharing the same three-leaf cut, truth-table DAG BFS
proves the minimum number of AND nodes through the configured bound. A found
strict improvement is globally rebuilt and all original outputs are preserved.
"""
from __future__ import annotations
import argparse, itertools, json, hashlib, time
from collections import defaultdict
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import aig


def mask_for(n): return (1 << (1 << n)) - 1

def inputs_tt(n):
    return tuple(sum(1 << q for q in range(1 << n) if (q >> i) & 1) for i in range(n))

def canon(tt, mask):
    tt &= mask
    return min(tt, tt ^ mask)

def eval_tt_lit(lit, vals, mask): return vals[lit // 2] ^ (mask if lit & 1 else 0)

def cut_for(root, nodes, n_inputs, limit=3):
    internal={root}; boundary=set()
    def fanins(j):
        a,b=nodes[j-n_inputs-1]
        return {x//2 for x in (a,b) if x//2}
    boundary |= fanins(root)
    while True:
        choices=[]
        for j in boundary:
            if j <= n_inputs: continue
            nb=(boundary-{j}) | fanins(j)
            if len(nb)<=limit: choices.append((len(nb),-j,j,nb))
        if not choices: break
        _,_,j,nb=min(choices)
        boundary=nb; internal.add(j)
    return tuple(sorted(boundary)), internal

def root_tt(root, leaves, nodes, n_inputs):
    mask=mask_for(len(leaves)); vals=[0]*(n_inputs+len(nodes)+1)
    for i,leaf in enumerate(leaves): vals[leaf]=inputs_tt(len(leaves))[i]
    leafset=set(leaves)
    for j in range(n_inputs+1,root+1):
        if j in leafset: continue
        a,b=nodes[j-n_inputs-1]
        vals[j]=eval_tt_lit(a,vals,mask)&eval_tt_lit(b,vals,mask)
    return eval_tt_lit(2*root,vals,mask)

def exact_dag(targets, n=3, max_gates=6, state_cap=250000):
    """BFS over canonical available truth functions. Exhaustive at each depth.

    A state is the set of all functions available as wires, modulo free output
    polarity. Every useful next AIG node is AND of two available literals.
    Identical functions are omitted because recomputing them cannot help.
    """
    mask=mask_for(n)
    base=frozenset(canon(x,mask) for x in (0,*inputs_tt(n)))
    goal=tuple(canon(x,mask) for x in targets)
    if set(goal)<=base: return {"minimum":0,"proof":"base wires cover outputs","states_by_depth":[1]}, ([],goal)
    frontier={base}; paths={base: []}; stats=[1]
    for depth in range(1,max_gates+1):
        nxt=set(); next_paths={}
        for state in frontier:
            wires=tuple(state)
            for a,b in itertools.combinations_with_replacement(wires,2):
                for pa in (0,1):
                    va=a ^ (mask if pa else 0)
                    for pb in (0,1):
                        vb=b ^ (mask if pb else 0)
                        k=canon(va&vb,mask)
                        if k in state: continue
                        ns=state|{k}
                        raw=va&vb
                        path=paths[state]+[(a,b,pa,pb,k,raw!=k)]
                        if set(goal)<=ns:
                            return {"minimum":depth,"proof":f"complete BFS exhausted all states at depths < {depth}","states_by_depth":stats+[len(nxt)+1]}, (path,goal)
                        if ns not in nxt:
                            nxt.add(ns); next_paths[ns]=path
                        if len(nxt)>state_cap:
                            return {"minimum":None,"proof":"bounded search stopped at state cap","states_by_depth":stats+[len(nxt)],"cap":state_cap},None
        frontier=nxt; paths=next_paths; stats.append(len(frontier))
        if not frontier: break
    return {"minimum":None,"proof":f"complete through {max_gates} AND nodes, no implementation found","states_by_depth":stats},None

def process(src,dst,stats_path,max_gates=6):
    old,outs=aig.read(src); n=len(old.inputs); m=len(old.nodes); started=time.time()
    groups=defaultdict(list); cuts={}; cones={}
    for root in range(n+1,n+m+1):
        leaves,cone=cut_for(root,old.nodes,n,3)
        if len(leaves)!=3: continue
        tt=root_tt(root,leaves,old.nodes,n)
        key=(leaves,tt)
        groups[leaves].append((root,tt,cone))
        cuts[root]=leaves; cones[root]=cone
    tested=[]; rewrites=[]
    # Keep only groups with a joint cone that has room to improve, then exact DAG BFS.
    candidates=[]
    for leaves,rows in groups.items():
        # Distinct functions, in pairs/triples, and avoid supersets already sharing roots.
        unique=[]
        seen=set()
        for row in rows:
            sig=canon(row[1],mask_for(len(leaves)))
            if sig not in seen: seen.add(sig); unique.append(row)
        if len(unique)<2: continue
        for k in (2,3):
            for bundle in itertools.combinations(unique,k):
                roots=tuple(r[0] for r in bundle)
                union=set().union(*(r[2] for r in bundle))
                # Require multi-output sharing to be meaningful in the original window.
                tts=tuple(r[1] for r in bundle)
                # Existing cut cone size counted by unique internal nodes. Shared boundary wires free.
                oldcost=len({j for j in union if j>n})
                if oldcost<2: continue
                candidates.append((oldcost,leaves,roots,tts,union))
    # Most promising local windows first. Deduplicate same roots/cut.
    candidates.sort(key=lambda x:(-x[0],len(x[1]),x[2]))
    local_wins=[]; used_roots=set()
    for oldcost,leaves,roots,tts,union in candidates:
        if any(r in used_roots for r in roots): continue
        proof,model=exact_dag(tts,len(leaves),max_gates)
        tested.append({"cut":list(leaves),"roots":list(roots),"outputs":len(roots),"old_cone_ands":oldcost,"exact_search":proof})
        if proof["minimum"] is None or proof["minimum"]>=oldcost: continue
        proof["_witness"]=model[0]
        local_wins.append((oldcost,leaves,roots,tts,union,proof))
        used_roots.update(roots)
    def rebuild(selected, write=False):
        # Reconstruct the entire reachable DAG after applying exactly these windows.
        outg=aig.Graph(n); mapped={0:0,**{i:outg.inputs[i-1] for i in range(1,n+1)}}
        root_owner={r:(leaves,roots,tts,proof) for _,leaves,roots,tts,_,proof in selected for r in roots}
        built={}
        for oldid,(oa,ob) in enumerate(old.nodes,n+1):
            if oldid in root_owner:
                leaves,roots,tts,proof=root_owner[oldid]
                if (leaves,roots) not in built:
                    path=proof["_witness"]; leafmap=[mapped[x] for x in leaves]; lm=mask_for(len(leaves))
                    local={0:0, **{canon(t,lm):leafmap[i] ^ (t != canon(t,lm)) for i,t in enumerate(inputs_tt(len(leaves)))}}
                    for la,lb,pa,pb,truth,outpol in path:
                        ll=outg.and_(local[la]^pa,local[lb]^pb)
                        local[truth]=ll^outpol
                    built[(leaves,roots)]={r:local[canon(tt,lm)]^(tt!=canon(tt,lm)) for r,tt in zip(roots,tts)}
                mapped[oldid]=built[(leaves,roots)][oldid]
            else:
                mapped[oldid]=outg.and_(mapped[oa//2]^(oa&1),mapped[ob//2]^(ob&1))
        newouts=[mapped[x//2]^(x&1) for x in outs]
        compact=aig.Graph(n); remap={0:0,**{lit:compact.inputs[i] for i,lit in enumerate(outg.inputs)}}
        def cp(lit):
            base=lit&~1
            if base not in remap:
                a,b=outg.nodes[base//2-n-1]; remap[base]=compact.and_(cp(a),cp(b))
            return remap[base]^(lit&1)
        co=[cp(x) for x in newouts]
        if write: compact.write(dst,co)
        return compact
    # Test each locally proven window against the whole reachable circuit. Keep
    # a rewrite only when it strictly reduces the full output-cone AIG.
    accepted=[]; best=m; trials=[]
    for row in local_wins:
        trial=rebuild(accepted+[row]); count=len(trial.nodes)
        trials.append({"roots":list(row[2]),"global_ands_with_trial":count,"global_delta_from_current":count-best,"kept":count<best})
        if count<best:
            accepted.append(row); best=count
    compact=rebuild(accepted,write=True)
    result={"input":str(src),"output":str(dst),"source_sha256":hashlib.sha256(src.read_bytes()).hexdigest(),"output_sha256":hashlib.sha256(dst.read_bytes()).hexdigest(),"inputs":n,"outputs":len(outs),"original_ands":m,"result_ands":len(compact.nodes),"delta_ands":len(compact.nodes)-m,"candidate_groups":len(candidates),"groups_checked":len(tested),"local_exact_improvements":len(local_wins),"globally_kept_rewrites":len(accepted),"max_gates":max_gates,"state_cap":250000,"elapsed_seconds":round(time.time()-started,3),"search":"complete BFS over sets of available 3-input truth functions, modulo free output polarity; bounded by gate depth and state cap","global_optimum_claimed":False,"tested":tested,"global_trials":trials,"rewrites":[{"cut":list(leaves),"roots":list(roots),"old_cone_ands":oldcost,"minimum_new_dag_ands":proof['minimum'],"proof":{k:v for k,v in proof.items() if k!='_witness'}} for oldcost,leaves,roots,tts,union,proof in accepted]}
    stats_path.write_text(json.dumps(result,indent=2)+"\n")
    return result

def main():
    p=argparse.ArgumentParser(); p.add_argument("source"); p.add_argument("output"); p.add_argument("stats"); p.add_argument("--max-gates",type=int,default=6)
    a=p.parse_args(); print(json.dumps(process(Path(a.source),Path(a.output),Path(a.stats),a.max_gates),indent=2))
if __name__=="__main__": main()
