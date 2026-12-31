"""Find restrictions with a single choice before a later two-way proof."""
import json,sys,subprocess,tempfile,random
from pathlib import Path
from functools import lru_cache
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from hidden import load,split

extended=False
early=False

@lru_cache(250000)
def solve(t,n,need):
    if (n==4 and (not extended or need<=4)) or (extended and n==3) or (early and n==5 and need<=4):
        if need>4:return
        words=t
        if extended:
            for width in range(n,5):
                words=tuple(x|(x<<(1<<width)) for x in words)
        print(need-1,len(words),*words,file=proc.stdin,flush=True)
        if proc.stdout.readline().strip()=='0':return dict(cost=need)
        if not extended or n==3 or (n==4 and need<=3):return
    opts=[]
    for j in reversed(range(n)):
        sub,forced,two,_=split(n,t,j,cofactor=mode)
        if two and need>n-1:
            a=solve(sub[0],n-1,need-2)
            if a is not None:
                b=solve(sub[1],n-1,need-2)
                if b:return dict(variable=j,children=[a,b])
        if forced and need<=2*(n-5)+5+int(extended):
            for b,x in enumerate(sub):
                if x:opts.append((j,b,x))
    random.Random(318).shuffle(opts)
    for j,b,x in opts:
        child=solve(x,n-1,need-1)
        if child:return dict(single=[j,b],child=child)

if __name__=='__main__':
    variant=sys.argv[1] if len(sys.argv)>1 else 'mixed'
    mode={'mixed':False,'cofactor':True,'polar':'polar','cover':'cover','pin':'pin'}[variant]
    goal=int(sys.argv[2]) if len(sys.argv)>2 else 42
    assert goal in range(42,48)
    with tempfile.TemporaryDirectory() as d:
        exe=Path(d)/'closure'
        subprocess.run(['g++','-std=c++17','-O3',ROOT/'closure.cpp','-o',exe],check=True)
        with subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as proc:
            try:
                result=solve(load(15),15,goal-21)
                print('found within search rules:',bool(result),solve.cache_info())
                if result:(ROOT/(variant+('' if goal==42 else str(goal))+'.json')).write_text(json.dumps(result,indent=1)+'\n')
            finally:proc.stdin.close()
