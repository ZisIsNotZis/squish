"""Exhaustive explanation of the first 933 -> 931 edge rewiring."""
from pathlib import Path
import json
from aig import read, tables
from resub.run import oracle

SRC = Path('results/dyck16/regroup.aag')
OUT = Path('results/edges/regroup/1.aag')
EDITS = [(86, 170, 402), (557, 170, 286)]


def evaluate(g, outs, edits=None, forced=None):
    edits = edits or {}
    mask, xs = tables(len(g.inputs))
    vals = [0, *xs]
    gates=dict(enumerate(g.nodes,len(g.inputs)+1)); memo={i:vals[i] for i in range(len(vals))}; active=set()
    def get(t):
        j=t//2
        if j not in memo:
            if j in active: raise ValueError('cycle')
            active.add(j)
            if forced is not None and j==forced[0]: y=forced[1]
            else:
                a,b=gates[j]; a=edits.get((j,a),a); b=edits.get((j,b),b)
                y=get(a)&get(b)
            active.remove(j); memo[j]=y
        return memo[j] ^ (mask if t&1 else 0)
    outputs=[get(t) for t in outs]
    for j in gates: get(2*j)
    vals=[memo[j] for j in range(len(gates)+len(g.inputs)+1)]
    return vals, outputs


def main():
    g, outs = read(SRC)
    n = len(g.inputs)
    expected = oracle(n)
    vals, base = evaluate(g, outs)
    nodes = dict(enumerate(g.nodes, n+1))
    root = 85
    rootval = vals[root]
    _, toggled = evaluate(g, outs, forced=(root, rootval ^ ((1 << (1 << n))-1)))
    changed_outputs = [i for i, (a,b) in enumerate(zip(base,toggled)) if a != b]
    positions = sorted({i//2 for i in changed_outputs})
    target_gates = [j for j,(a,b) in nodes.items() if a//2 == root or b//2 == root]
    # Separate the simultaneous root perturbation from each user perturbation.
    care = 0
    for a,b in zip(base,toggled): care |= (a ^ b)
    pins=[]
    for j,pin,repl in EDITS:
        a,b=nodes[j]
        other=b if a==pin else a
        _, toggled_gate = evaluate(g, outs, forced=(j, vals[j] ^ ((1 << (1 << n))-1)))
        gate_care=0
        for before,after in zip(base,toggled_gate): gate_care |= before ^ after
        live=gate_care & (vals[other//2] ^ (((1 << (1 << n))-1) if other&1 else 0))
        old=vals[pin//2] ^ (((1 << (1 << n))-1) if pin&1 else 0)
        # Existing signed wire candidates, reduced modulo identical truth tables.
        candidates=[]; classes={}
        allvals=vals
        for litid in range(2*len(allvals)):
            f=allvals[litid//2] ^ (((1 << (1 << n))-1) if litid&1 else 0)
            if ((old^f)&live)==0:
                candidates.append(litid)
                classes.setdefault(min(f, f ^ ((1 << (1 << n))-1)), []).append(litid)
        pins.append(dict(gate=j, old_pin=pin, other_pin=other,
                         care_assignments=live.bit_count(), gate_care_assignments=gate_care.bit_count(), care_hex=hex(live),
                         acceptable_existing_literals=candidates,
                         acceptable_function_classes=len(classes), replacement=repl,
                         replacement_ok=(((old ^ (allvals[repl//2] ^ (((1 << (1 << n))-1) if repl&1 else 0))) & live)==0)))
    isolated=[]
    for e in EDITS:
        _, y=evaluate(g,outs,{(e[0],e[1]):e[2]})
        isolated.append(dict(edit=e, outputs_equal=(y==base), mismatch_bits=sum((x^z).bit_count() for x,z in zip(y,base))))
    new, together=evaluate(g,outs,{(j,p):r for j,p,r in EDITS})
    candidate, coutputs=read(OUT)
    _, final=evaluate(candidate,coutputs)
    common=set(pins[0]['acceptable_existing_literals']) & set(pins[1]['acceptable_existing_literals'])
    mask=tables(n)[0]
    joint=[t for t in range(2*len(vals))
           if not (rootval ^ vals[t//2] ^ (mask if t&1 else 0)) & care]
    assert joint==[170] and target_gates==[86,557] and root not in [t//2 for t in outs]
    assert all(p['replacement_ok'] for p in pins) and all(r['outputs_equal'] for r in isolated)
    assert base==expected==final==together
    assert new[557]^new[840] in (0,mask)
    assert all(new[86]^v not in (0,mask) for j,v in enumerate(new) if j!=86)
    result=dict(joint_root_literals=joint, merged_inverted=new[557]!=new[840], source=str(SRC), destination=str(OUT), assignments=1<<n,
                baseline_gates=len(g.nodes), result_gates=len(candidate.nodes),
                outputs=30, baseline_matches_oracle=(base==expected), result_matches_baseline=(final==base),
                result_matches_oracle=(final==expected), direct_fanout_gates=target_gates,
                root85_positions_with_any_observable_output=positions,
                root85_changed_output_indices=changed_outputs,
                root85_care_assignments=care.bit_count(), pins=pins,
                common_existing_replacements=sorted(common), common_nontrivial_replacements=sorted(common-{170}),
                isolated=isolated,
                together_matches_baseline=(together==base),
                combined_mismatch_bits=sum((x^z).bit_count() for x,z in zip(together,base)),
                gate_reduction_explanation={'node_85':'becomes dead because both direct fanouts are rewired',
                    'node_557':'rewritten function shares a complement class with node 840',
                    'node_86':'remains distinct'},
                note='Candidate literals satisfy exact per-pin output observability conditions over all assignments.')
    Path('results/edges/case.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('pins',)},indent=2))

if __name__=='__main__': main()
