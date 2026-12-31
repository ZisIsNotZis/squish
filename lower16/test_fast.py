"""Compare incremental and original closure on real leaves and both budget sides."""
import json,subprocess,tempfile
from tight import leaves,ROOT

if __name__=='__main__':
    labels=(ROOT.parent/'models/dyck/oracle16.txt').read_text().splitlines()
    rows=[[c==t for c in r for t in 'PT'] for r in labels]
    cases=set()
    for name in ('adaptive','cover44','pin44'):
        for goal,k in leaves(rows,json.loads((ROOT/(name+'.json')).read_text())):
            for budget in (k-1,k):
                if budget<=3:cases.add((budget,tuple(sorted(goal))))
    data=''.join(' '.join(map(str,[k,len(t),*t]))+'\n' for k,t in sorted(cases))
    data5=''.join(' '.join(map(str,[k,len(t),*(x|(x<<16) for x in t)]))+'\n' for k,t in sorted(cases))
    with tempfile.TemporaryDirectory() as d:
        def run(src):
            exe=d+'/'+src
            subprocess.run(['g++','-O3','-std=c++17',ROOT/(src+'.cpp'),'-o',exe],check=True)
            return subprocess.check_output([exe],input=data if src=="closure" else data5,text=True).splitlines()
        ref=run('closure')
        new=run('fast')
        assert ref==new and len(new)==len(cases)
        print(len(new),new.count('0'),new.count('1'))
