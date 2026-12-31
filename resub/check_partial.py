"""Replay every isolated positive hit independently of the search and batch order."""
from pathlib import Path
import json
from run import oracle
from aig import read,tables


def check(g,outs,hit,expected):
    root=hit['root']
    expr=hit['expr']
    n=len(g.inputs)
    mask,inputs=tables(n)
    memo={i:v for i,v in enumerate([0,*inputs])}
    active=set()
    def get(t):
        i=t//2
        if i not in memo:
            assert i not in active
            active.add(i)
            if i==root:
                x=get(expr[0])
                if len(expr)==3:x=(x&get(expr[1]))^(mask*expr[2])
                if len(expr)==5:
                    y=(get(expr[1])&get(expr[2]))^(mask*expr[3])
                    x=(x&y)^(mask*expr[4])
            else:
                a,b=g.nodes[i-n-1]
                x=get(a)&get(b)
            memo[i]=x
            active.remove(i)
        return memo[i]^(mask*(t&1))
    assert [get(t) for t in outs]==expected
    original_live=len(memo)-n-2
    assert len(g.nodes)-original_live-len(expr)//2==hit['saved']>0


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    expected=oracle(15)
    for base in ('edges','edges_short','balanced','balanced_short'):
        reports=json.loads((Path('results/partial')/base/'report.json').read_text())
        count=0
        for row in reports:
            g,y=read(row['source'])
            for scan in [row['search'],row.get('outside')]:
                if not scan:continue
                assert scan['stats']['roots']==len(g.nodes)
                for hit in scan['hits']:
                    check(g,y,hit,expected)
                    count+=1
        folder=Path('results/partial')/base
        outside=json.loads((folder/'outside.json').read_text()) if (folder/'outside.json').exists() else []
        extra=[(folder/f'outside{i}.aag',row['remaining']) for i,row in enumerate(outside,1)]
        if base=='edges_short':
            extra.append((folder/'depth37.aag',json.loads((folder/'depth_scan.json').read_text())))
        for path,scan in extra:
            g,y=read(path)
            assert scan['stats']['roots']==len(g.nodes)
            for hit in scan['hits']:
                check(g,y,hit,expected)
                count+=1
        print(base,len(reports),count)
