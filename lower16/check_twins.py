"""Independently check all counterexamples to ninth-step rerouting."""
from check_residual import ROOT,targets,restrict,verify_case,json,tempfile,Path
from replay import cover

def signature(rows):
    return frozenset(targets(rows))

def check():
    tree=json.loads((ROOT/'cover44.json').read_text())
    raw=(ROOT.parent/'models/dyck/oracle16.txt').read_text().splitlines()
    assert len(raw)==32768 and all(len(r)==15 and set(r)<=set('FPT') for r in raw)
    rows=[[c==t for c in r for t in 'PT'] for r in raw]
    parents={}
    cases={}
    doubles=set()
    for path in ('00000101','10000101'):
        axes=list(range(15))
        local,node=rows,tree
        fixed={}
        for bit in path:
            j=node['variable']
            fixed[axes[j]]=int(bit)
            axes[j]=axes[-1]
            axes.pop()
            local=restrict(local,j)[int(bit)]
            node=node['children'][int(bit)]
        assert axes==[0,1,2,7,4,5,8]
        print(path,fixed,axes)
        parents[path]=signature(local)
        for j in range(7):
            if cover(local,j,True):
                doubles.add((path,j))
            for b,sub in enumerate(restrict(local,j)):
                if targets(sub):cases[path,j,b]=sub
    a,b=parents.values()
    assert b<a and (len(a),len(b))==(14,13)
    assert signature(cases['00000101',5,0])==signature(cases['10000101',5,0])
    seen=set()
    cheap=set()
    six=set()
    with tempfile.TemporaryDirectory() as tmp:
        for record in json.loads((ROOT/'twins.json').read_text()):
            group=[tuple(x) for x in record['cases']]
            assert len({signature(cases[x]) for x in group})==1
            for x in group:
                assert x not in seen
                seen.add(x)
                for trial in (record,record.get("higher"),record.get("extended")):
                    if trial and trial['status']=='SAT':
                        cost=verify_case(cases[x],trial,trial['hidden']+1,Path(tmp))
                        assert cost<=6
                        six.add(x)
                        if cost<=5:cheap.add(x)
    assert seen==set(cases)
    assert doubles=={(p,j) for p in parents for j in range(3,7)}
    assert doubles<={x[:2] for x in cheap}
    print(len(cheap),'cheap branches across',len(doubles),'double choices')
    print('no verified six-helper construction:',sorted(set(cases)-six))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    check()
