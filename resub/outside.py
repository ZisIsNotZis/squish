"""Continue the recorded outside-only control until no hit remains."""
from partial import Path,json,verify,oracle,read,replace,parallel
import sys

def control(base):
    folder=Path('results/partial')/base
    first=json.loads((folder/'report.json').read_text())[0]
    path=Path(first['source'])
    result=first['outside']
    expected=oracle(15)
    report=[]
    while result['hits']:
        g,y=read(path)
        hit=max(result['hits'],key=lambda r:r['saved'])
        h,z=replace(g,y,{hit['root']:hit['expr']})
        path=folder/f'outside{len(report)+1}.aag'
        h.write(path,z)
        score=verify(path,15,expected)
        assert not score['mismatches'] and score['ands']<len(g.nodes)
        result=parallel(h,z,False,None)
        report.append(dict(edit=hit,score=score,remaining=result))
        print(base,score,len(result['hits']),flush=True)
    (folder/'outside.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':control(sys.argv[1])
