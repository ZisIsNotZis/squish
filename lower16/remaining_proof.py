"""Uncut exact synthesis and DRAT generation for each distinct remaining case."""
from remaining import groups
from twin_proof import generate
from functools import partial
from multiprocessing import Pool

if __name__=='__main__':
    tasks=[(paths[0],t,k) for (t,need),paths in groups().items() for k in range(need)]
    with Pool(8) as pool:
        pool.map(partial(generate,family='remaining',limit=3000000),
                 sorted(tasks,key=lambda x:-x[2]),chunksize=1)
