"""Compare whole-cone deletion with partial retention at fixed input graphs."""
import json,sys,time
from pathlib import Path
from unordered import parallel,replace,read,oracle,verify


def run(base):
    path=Path('results/dyck16')/(base+'.aag')
    folder=Path('results/partial')/base
    folder.mkdir(parents=True,exist_ok=True)
    expected=oracle(15)
    report=[]
    while True:
        g,y=read(path)
        start=verify(path,15,expected)
        assert not start['mismatches']
        item=dict(source=str(path),start=start)
        if not report:
            item['outside']=parallel(g,y,False,None)
        before=time.monotonic()
        result=parallel(g,y,False,None,True)
        item.update(search=result,seconds=round(time.monotonic()-before,3))
        edits={}
        best=len(g.nodes)
        trials=[]
        for hit in sorted(result['hits'],key=lambda h:-h['saved']):
            j=hit['root']
            trial={**edits,j:hit['expr']}
            try:h,z=replace(g,y,trial)
            except ValueError as e:
                if str(e)!='cycle':raise
                trials.append(dict(root=j,cycle=True))
                continue
            tmp=folder/'candidate.tmp'
            h.write(tmp,z)
            check=verify(tmp,15,expected)
            ok=not check['mismatches'] and check['ands']<best
            trials.append(dict(root=j,accepted=ok,**check))
            if ok:
                edits=trial
                best=check['ands']
                path=folder/f'{len(report)+1}.aag'
                tmp.replace(path)
            else:tmp.unlink()
        item['trials']=trials
        report.append(item)
        (folder/'report.json').write_text(json.dumps(report,indent=2)+'\n')
        print(base,len(g.nodes),len(result['hits']),best,flush=True)
        if not edits:break


if __name__=='__main__':
    run(sys.argv[1])
