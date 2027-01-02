"""Test whether the tight leaf cost survives one level of unrestricted synthesis."""
from ancestors import collect
from twin_proof import generate
from functools import partial
from multiprocessing import Pool

if __name__=='__main__':
    tasks=[(str(i),t,k) for i,(t,need) in enumerate(sorted(collect())) for k in range(need+2)]
    with Pool(6) as pool:
        pool.map(partial(generate,family='parents',limit=1500000,n=5),sorted(tasks,key=lambda x:-x[2]),chunksize=1)
