"""Factorial ablation of every expression changed by feedback2."""
import json, tempfile
from pathlib import Path
from formulas import ROOT, SEED, score


def variants():
    candidate = json.loads((ROOT/'feedback.json').read_text())['feedback2']
    if candidate['init']!=SEED['init']:
        raise ValueError('initial state changed')
    changes = [(p,i) for p in ('odd','even') for i,v in enumerate(SEED[p]) if candidate[p][i]!=v]
    if len(changes)!=5:
        raise ValueError(changes)
    rules = {}
    for mask in range(32):
        rule = {k:list(v) for k,v in SEED.items()}
        for bit,(phase,i) in enumerate(changes):
            if mask>>bit&1:
                rule[phase][i] = candidate[phase][i]
        rules[str(mask)] = rule
    if rules['31']!=candidate:
        raise ValueError('unexpected candidate')
    return changes,rules


if __name__=='__main__':
    changes,rules = variants()
    with tempfile.TemporaryDirectory() as d:
        results = {str(n+1):score(n,rules,Path(d)) for n in (7,15)}
    (ROOT/'ablation.json').write_text(json.dumps(dict(changes=changes,results=results),indent=2))
