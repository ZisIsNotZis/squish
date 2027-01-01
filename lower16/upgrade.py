"""Revisit unresolved frontier rows with four-helper exclusion at five inputs."""
import json, tempfile, subprocess, multiprocessing as mp
from collections import Counter
from frontier import ROOT,load,split,prefixes

def init(exe):
    global solver
    solver=subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)

def leaf(t,k):
    print(k-1,len(t),*t,file=solver.stdin,flush=True)
    status=solver.stdout.readline().strip()
    if status not in ('0','1'):raise RuntimeError(status)
    return {'cost':k} if status=='0' else None

def upgrade(case):
    path,t,need=case
    choices=[split(6,t,j,cofactor='pin') for j in range(6)]
    if need==6:
        # Prefer the branch with the largest output set.
        for _,j,b in sorted((-len(x),j,b) for j,(sub,forced,*_) in enumerate(choices)
                            if forced for b,x in enumerate(sub)):
            proof=leaf(choices[j][0][b],5)
            if proof:return path,dict(single=[j,b],child=proof)
    if need==7:
        for j,(sub,_,two,_) in enumerate(choices):
            if two:
                a=leaf(sub[0],5)
                if a:
                    b=leaf(sub[1],5)
                    if b:return path,dict(variable=j,children=[a,b])
    return path,None

if __name__=='__main__':
    old=json.loads((ROOT/'frontier.json').read_text())
    tree=json.loads((ROOT/'cover44.json').read_text())
    todo={r['path'] for r in old if not r['proof']}
    cases=[x for x in prefixes(load(15),15,24,tree,'') if x[0] in todo]
    with tempfile.TemporaryDirectory() as d:
        exe=d+'/fast'
        subprocess.run(['g++','-O3','-std=c++17',ROOT/'fast.cpp','-o',exe],check=True)
        with mp.Pool(8,init,(exe,)) as pool:
            found=dict(pool.map(upgrade,cases,chunksize=1))
    print(Counter((k,bool(found[path])) for path,t,k in cases))
    (ROOT/'upgrade.json').write_text(json.dumps(found,indent=1)+'\n')
