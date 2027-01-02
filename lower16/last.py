"""Replace the final two single steps by two adaptive double steps."""
from remaining import ROOT,load,split,json
from multiprocessing import Pool
from twins import attempt

def options(single=False):
    start=load(15)
    root=json.loads((ROOT/'cover44.json').read_text())
    states=set()
    for p in ('0001000','0010000','0110000','1010000'):
        t,node=start,root
        for i,b in enumerate(p):
            t=split(15-i,t,node['variable'])[0][int(b)]
            node=node['children'][int(b)]
        states.add(t)
    t,=states
    for j in range(8):
        sub,_,two,_=split(8,t,j,cofactor='pin')
        if not two:continue
        for b,x in enumerate(sub):
            for k in range(7):
                subs,forced,d,_=split(7,x,k,cofactor='pin')
                if single and forced:
                    for v,y in enumerate(subs):yield (j,b,k,v),y
                elif not single and d:yield (j,b,k),subs

if __name__=='__main__':
    opts=dict(options())
    cases=list(dict.fromkeys(x for pair in opts.values() for x in pair))
    with Pool(10) as pool:
        results=pool.map(attempt,[(x,5,220000,'cadical195') for x in cases])
    index={x:i for i,x in enumerate(cases)}
    data={}
    for key,pair in opts.items():
        ids=[index[x] for x in pair]
        data[''.join(map(str,key))]=ids
        statuses=[results[i]['status'] for i in ids]
        if 'SAT' not in statuses:print(key,ids,statuses)
    print(len(cases),len(opts))
    (ROOT/'last.json').write_text(json.dumps(dict(options=data,results=results),indent=1)+'\n')
