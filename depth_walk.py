"""Fixed-budget neutral or strictly shallower pin moves, then reassociation."""
import random,json
from multiprocessing import Pool
from depth_search import Path,read,balance,lower,metric,oracle,verify


def walk(params):
    base,seed,neutral=params
    mode='neutral' if neutral else 'strict'
    folder=Path('results/depth/walk')
    folder.mkdir(parents=True,exist_ok=True)
    rng=random.Random(seed)
    expected=oracle(15)
    src=Path('results/depth')/base
    g,y=read(src)
    start=metric(g,y)[0]
    report=[]
    best=start
    name=f'{src.parent.name}-{mode}-{seed}.aag'
    for step in range(6):
        # Randomize the eligible edges in both arms; vary only the depth cutoff.
        (g,y),total,used=lower(g,y,expected,rng,neutral)
        h,z=balance(g,y)
        if metric(h,z)[0]<metric(g,y)[0]:g,y=h,z
        cost=metric(g,y)[0]
        report.append(dict(step=step,selected=total,applied=used,cost=cost))
        if cost<best:
            g.write(folder/name,y)
            assert not verify(folder/name,15,expected)['mismatches']
            best=cost
    return dict(base=base,seed=seed,mode=mode,start=start,steps=report,best=best,
                file=name if best<start else None)


if __name__=='__main__':
    tasks=[(base,seed,neutral) for base in ['partial-both/5.aag','partial_short-both/4.aag']
           for seed in range(8) for neutral in (False,True)]
    with Pool(6) as p:records=p.map(walk,tasks)
    Path('results/depth/walk/report.json').write_text(json.dumps(records,indent=2)+'\n')
    for r in records:print(r['mode'],r['seed'],r['best'])
