# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = ["z3-solver==4.15.4.0"]
# ///
"""Record the model's exact response. Interpret bounded Boolean expressions only."""
import json
import time
import os
import urllib.request
from pathlib import Path

path = Path("results/invention")
path.mkdir(exist_ok=True)
payload = dict(model="default",temperature=0,max_tokens=4096,messages=[dict(role="user",content=f"""Propose a smaller Boolean DAG for a two-block discrete Transformer. n even, n>=8. b_i=x_i XOR (i mod 2), t_i=x_[i mod 2], s=t_j at first j with b_j=0 else s=0. y_i=b_i ? NOT s : t_i. Existing shared circuit costs ~4n AND with free inversion, s already shared. Return one JSON object with keys idea,even,odd,first,second. Except idea, values are expressions for y_i at even i>=2, odd i>=3, i=0, i=1 respectively. Expressions must be arrays ["and",left,right], ["or",left,right], ["not",child] or a leaf string "x" (current bit), "a" (x0), "b" (x1), "s". Repeated subexpressions merged automatically. Use consequences of s to invent cheaper logic.""")])
if __name__=="__main__":
    response = path/"llm-response.json"
    if not response.exists():
        body = json.dumps(payload).encode()
        (path/"llm-request.json").write_bytes(body)
        start = time.perf_counter()
        req = urllib.request.Request(os.environ["SQUISH_CHAT_URL"],body,{"Content-Type":"application/json"})
        with urllib.request.urlopen(req,timeout=600) as f:
            reply = json.load(f)
        reply["elapsed_s"] = time.perf_counter()-start
        reply["choices"][0]["message"].pop("reasoning_content",None)
        response.write_text(json.dumps(reply,indent=2,ensure_ascii=False))
    raw = json.loads(response.read_text())["choices"][0]["message"]["content"]
    candidate = json.loads(raw[raw.index("{"):raw.rindex("}")+1])
    print(candidate)
    from symbolic import prove,spec,z
    from compare import abc,SAT
    from aig import Graph,sweep
    for n in (8,16,32):
        g = Graph(n)
        x = g.inputs
        s = 0
        for i in reversed(range(2,n)):
            s = g.and_(x[i]^1,s) if i%2 else g.or_(x[i]^1,s)
        s = g.and_(x[0],g.or_(x[1],s))
        def parse(expr,bit):
            if isinstance(expr,str):
                return dict(a=x[0],b=x[1],s=s,x=bit)[expr]
            op,*args = expr
            fn = {"nand":lambda a,b:g.and_(a,b)^1,"not":lambda a:a^1,"and":g.and_,"or":g.or_}[op]
            return fn(*(parse(arg,bit) for arg in args))
        outs = [parse(candidate[["first","second"][i] if i<2 else ["even","odd"][i%2]],bit) for i,bit in enumerate(x)]
        g,outs = sweep(g,outs)
        src = path/f"n{n}.aag"
        g.write(src,outs)
        xs = z.Bools(" ".join(f"x{i}" for i in range(n)))
        expected = spec(xs,2)
        check = prove(src,xs,expected)
        if check["status"]=="unsat":
            dst = path/f"n{n}_sat.aag"
            abc(src,dst,SAT)
            check["abc_sat"] = prove(dst,xs,expected)
        print(n,check["status"],check["ands"],check.get("abc_sat",{}).get("ands"),flush=True)
        src.with_suffix(".json").write_text(json.dumps(check,indent=2))
