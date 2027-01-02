"""Count surviving first gates when a second hidden gate must be shared."""
from ancestors import collect,ROOT,json,first
from shared_five import scores,subprocess,tempfile
import shared_five as f
from multiprocessing import Pool

def study(task):
    exe,t,h=task
    u=tuple(sorted((*t,h)))
    with subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as proc:
        f.solver=proc
        bound=max(scores(u))
        second=first(5,u)
        survivors=sum(max(scores(tuple(sorted((*u,g)))))<4 for g in second)
        proc.stdin.close()
    return dict(first=h,bound=bound,second=len(second),survivors=survivors)

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:
        exe=d+'/closure'
        subprocess.run(['g++','-std=c++17','-O3',ROOT/'closure.cpp','-o',exe],check=True)
        with Pool(8) as pool:
            for i,(t,k) in enumerate(sorted(collect())):
                assert k==5
                results=pool.map(study,[(exe,t,h) for h in first(5,t)])
                print(i,len(results),sum(r['bound']<5 for r in results),
                      sum(r['second'] for r in results),
                      sum(r['bound']<5 and r['survivors']>0 for r in results))
                (ROOT/'parents'/str(i)/'joint.json').write_text(json.dumps(results,indent=1)+'\n')
