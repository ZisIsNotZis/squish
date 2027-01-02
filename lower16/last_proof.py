"""Select an uncut six-helper exclusion followed by its complementary branch."""
from last import options,Pool,ROOT,json
from twin_proof import generate
from functools import partial

def run(tasks):
    with Pool(8) as pool:
        pool.map(partial(generate,family='last',limit=2000000),tasks,chunksize=1)

if __name__=='__main__':
    data=json.loads((ROOT/'last_single.json').read_text())
    single={''.join(map(str,key)):x for key,x in options(True)}
    double={''.join(map(str,key)):pair for key,pair in options()}
    keys=[key for key,i in data['options'].items() if data['results'][i]['status']!='SAT']
    run([(key,single[key],6) for key in keys])
    for key in keys:
        if json.loads((ROOT/'last'/key/'k6.json').read_text())['status']=='UNSAT':
            other={'3':'302','4':'415','7':'712'}[key[0]]
            print('selected',key,other,flush=True)
            run([(key,single[key],k) for k in range(6)]+
                [(other+str(b),x,k) for b,x in enumerate(double[other]) for k in range(6)])
            break
