"""Alternate depth reductions and partial-cone resynthesis to a fixed point."""
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent/'resub'))
from unordered import parallel,replace
from depth_search import lower,balance,metric,score,read,verify,oracle
from check_partial import check


def run(base):
    root=Path('results/depth/cycle')/base
    root.mkdir(parents=True,exist_ok=True)
    src=Path('results/partial')/base/'3.aag'
    expected=oracle(15)
    g,y=read(src)
    records=[]
    while True:
        entry=dict(start=metric(g,y)[0],steps=[])
        while True:
            old=metric(g,y)[0]
            h,z=balance(g,y)
            if metric(h,z)[0]<old:g,y=h,z
            (g,y),eligible,used=lower(g,y,expected)
            assert score(g,y,expected)
            if metric(g,y)[0]==old:break
            entry['steps'].append(dict(eligible=eligible,used=used,end=metric(g,y)[0]))
        if not entry['steps']:break
        i=len(records)
        path=root/f'{i}-depth.aag'
        g.write(path,y)
        entry['depth']=verify(path,15,expected)
        assert not entry['depth']['mismatches']
        result=parallel(g,y,False,None,True)
        entry.update(result=result,trials=[])
        edits={}
        best=len(g.nodes)
        for hit in sorted(result['hits'],key=lambda h:-h['saved']):
            check(g,y,hit,expected)
            j=hit['root']
            trial={**edits,j:hit['expr']}
            try:h,z=replace(g,y,trial)
            except ValueError as exc:
                if str(exc)!='cycle':raise
                entry['trials'].append(dict(root=j,cycle=True))
                continue
            cost=score(h,z,expected)
            entry['trials'].append(dict(root=j,cost=cost))
            if cost and cost[0]<best:
                best=cost[0]
                edits=trial
        if edits:
            g,y=replace(g,y,edits)
            path=root/f'{i}-area.aag'
            g.write(path,y)
        entry['end']=verify(path,15,expected)
        assert not entry['end']['mismatches']
        records.append(entry)
        (root/'report.json').write_text(json.dumps(records,indent=2)+'\n')
        print(base,i,entry['depth']['ands'],entry['depth']['depth'],len(result['hits']),best,flush=True)
        if not edits:break


if __name__=='__main__':run(sys.argv[1])
