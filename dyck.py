"""Compile the pinned three-block categorical Transformer Program into one AIG."""
import ast,csv,hashlib,itertools,json,time,resource,sys
from decimal import Decimal
from pathlib import Path
from aig import Graph,sweep,verify,bdd
from bench import truth

MODEL = Path("models/dyck")
SOURCE = MODEL/"dyck1.py"
WEIGHTS = MODEL/"dyck1_weights.csv"


def load():
    if hashlib.sha256(SOURCE.read_bytes()).hexdigest()!="d34f5262e145a91729c9aeca6cbec8f752e8b6815f4d9c2c796b9d62ec31f45a":
        raise ValueError("Changed upstream source")
    if hashlib.sha256(WEIGHTS.read_bytes()).hexdigest()!="d8f92934ac8faa8bb3600bb7d60a98edcada25356d5ccdf033b935a67432108a":
        raise ValueError("Changed upstream weights")
    run = next(v for v in ast.parse(SOURCE.read_text()).body if getattr(v,"name",None)=="run")
    funcs = [v for v in run.body if isinstance(v,ast.FunctionDef)]
    scope = {"__builtins__":{}}
    # Only pinned and inspected local predicate and categorical MLP definitions.
    exec(compile(ast.Module(body=funcs,type_ignores=[]),str(SOURCE),"exec"),scope)
    with WEIGHTS.open() as f:
        rd = csv.reader(f)
        if next(rd)!=["feature","value","F","P","T"]:
            raise ValueError("Class order")
        values = {(k,v):tuple(map(Decimal,w)) for k,v,*w in rd}
    scale = 10**max(-x.as_tuple().exponent for row in values.values() for x in row)
    weights = {k:tuple(int(x*scale) for x in row) for k,row in values.items()}
    return run,scope,weights,scale


def merge(g,out,key,value):
    if value:
        out[key] = g.or_(out.get(key,0),value)


def apply(g,fn,*values):
    table = {}
    for keys in itertools.product(*values):
        active = 1
        for key,col in zip(keys,values):
            active = g.and_(active,col[key])
        merge(g,table,fn(*keys),active)
    return table


def attend(g,keys,queries,values,fn):
    output = []
    for i,q in enumerate(queries):
        matches = [apply(g,fn,q,k).get(True,0) for k in keys[:i+1]]
        # If self matches, its priority is match count. Earlier ties beat self.
        ge = [1]+[0]*(i+1)
        for m in matches:
            ge = [1]+[g.mux(m,ge[j-1],ge[j]) for j in range(1,i+2)]
        take_self = matches[i]
        chosen = {}
        found = 0
        for j in reversed(range(i)):
            win = g.and_(matches[j],found^1)
            found = g.or_(found,matches[j])
            beat = g.and_(win,ge[i-j])
            take_self = g.and_(take_self,beat^1)
            for key,v in values[j].items():
                merge(g,chosen,key,g.and_(win,v))
        for key,v in values[0].items():
            merge(g,chosen,key,g.and_(found^1,v))
        output.append({k:g.mux(take_self,values[i].get(k,0),chosen.get(k,0)) for k in chosen.keys()|values[i].keys()})
    return output


def features(g,run,fn):
    n = len(g.inputs)+1
    h = {"tokens":[{"<s>":1}]+[{"(":x^1,")":x} for x in g.inputs],
         "positions":[{i:1} for i in range(n)],"ones":[{"_":1} for _ in range(n)]}
    for v in run.body:
        if not isinstance(v,ast.Assign):
            continue
        key = v.targets[0].id if isinstance(v.targets[0],ast.Name) else ""
        if key.endswith("_pattern"):
            keys,queries,predicate = [a.id for a in v.value.args]
        elif key.endswith("_outputs"):
            if hasattr(g,"boundary"):
                if key.startswith("attn_") and key.endswith("_0_outputs"):
                    g.boundary("layer")
                g.boundary("head")
            if key.startswith("attn"):
                vals = v.value.args[1].id
                h[key] = attend(g,h[keys],h[queries],h[vals],fn[predicate])
            else:
                source = v.value.generators[0].iter
                columns = [source] if isinstance(source,ast.Name) else source.args
                h[key] = [apply(g,fn[v.value.elt.func.id],*args) for args in zip(*(h[c.id] for c in columns))]
    if len(h)!=39:
        raise ValueError("Expected 24 attention heads, 12 MLPs, 3 inputs")
    return h


def add(g,a,b):
    carry = 0
    out = []
    for x,y in zip(a,b):
        t = g.xor(x,y)
        out.append(g.xor(t,carry))
        carry = g.mux(t,carry,x)
    return out


def classify(g,h,w,i):
    # Exact decimal differences. Final discrete labels must also pass exhaustive
    # comparison with the upstream floating-point classifier.
    def less(a,b):
        terms = []
        bound = 0
        for name,values in h.items():
            row = [(lit,w[name,str(key)][a]-w[name,str(key)][b]) for key,lit in values[i].items()]
            bound += max(abs(x) for _,x in row)
            terms.append(row)
        width = 1+bound.bit_length()
        words = []
        for row in terms:
            word = [0]*width
            for lit,value in row:
                for j in range(width):
                    if value>>j&1:
                        word[j] = g.or_(word[j],lit)
            words.append(word)
        while len(words)>1:
            words = [add(g,x,y) for x,y in zip(words[::2],words[1::2])]+(words[-1:] if len(words)%2 else [])
        return words[0][-1]
    fp,ft,pt = less(0,1),less(0,2),less(1,2)
    return [g.and_(fp,pt^1),g.and_(ft,pt)]  # F=00, P=01, T=10 (LSB first)


def build(n):
    root = Path(f"results/dyck{n}")
    root.mkdir(exist_ok=True,parents=True)
    run,fn,w,scale = load()
    start = time.perf_counter()
    g = Graph(n-1)
    h = features(g,run,fn)
    feature_nodes = len(g.nodes)
    outs = [y for i in range(1,n) for y in classify(g,h,w,i)]
    g,outs = sweep(g,outs)
    g.write(root/"structured.aag",outs)
    info = dict(ands=len(g.nodes),feature_nodes_constructed=feature_nodes,scale=scale,
                seconds=time.perf_counter()-start,peak_process_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (root/"build.json").write_text(json.dumps(info,indent=2))
    print(n,info,flush=True)


if __name__=="__main__":
    for n in (8,16):
        build(n)
