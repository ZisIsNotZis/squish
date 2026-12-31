"""Change CSE boundaries without altering architecture or labels."""
import json,time,resource,sys
from pathlib import Path
from aig import Graph,sweep
from dyck import load,features,classify


class Scoped(Graph):
    def __init__(self,n,mode):
        super().__init__(n,mode!="raw")
        self.mode = mode
    def boundary(self,kind):
        if self.mode=="fold" or (self.mode=="head" and kind=="head") or (self.mode=="layer" and kind=="layer") or (self.mode=="token" and kind=="token"):
            self.cache = {}
    def and_(self,a,b):
        if self.mode=="fold":
            self.cache.clear()
        return super().and_(a,b)


def run(n,mode):
    root = Path(f"results/dyck{n}")
    program,functions,weights,scale = load()
    start = time.perf_counter()
    g = Scoped(n-1,mode)
    h = features(g,program,functions)
    features_built = len(g.nodes)
    outputs = []
    for i in range(1,n):
        g.boundary("token")
        outputs.extend(classify(g,h,weights,i))
    built = len(g.nodes)
    g,outputs = sweep(g,outputs)
    dst = root/(mode+".aag")
    g.write(dst,outputs)
    result = dict(ands=len(g.nodes),constructed=built,features_built=features_built,
        peak_process_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        seconds=time.perf_counter()-start)
    dst.with_suffix(".json").write_text(json.dumps(result,indent=2))
    print(n,mode,result,flush=True)

if __name__=="__main__":
    run(int(sys.argv[1]),sys.argv[2])
