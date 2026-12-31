# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = ["z3-solver==4.15.4.0"]
# ///
"""Record the model's exact response. Only a permutation reaches the compiler."""
import json
import time
import os
import urllib.request
from pathlib import Path
from aig import bdd,verify

path = Path("results/dyck16")
payload = dict(model="default",temperature=0,max_tokens=3072,messages=[dict(role="user",content="""Invent a transform to optimize the 3-layer Dyck-1 transformer classifier Boolean DAG. Input 15 bits x0..14 (0 open, 1 close). Each prefix predicts F invalid, P valid unfinished, T balanced. The trained model deviates from perfect Dyck on 1865 of 32768 sequences. Per-position sequence errors [0,0,0,0,0,0,0,0,0,32,256,296,428,758,896]. Current best 1316 AND: compute ideal Dyck in one-hot logic, plus XOR the model-minus-ideal residual from a multi-root complemented ROBDD in reverse order 14..0, then ABC. Propose one better encoding/order. Return JSON object with keys reason, order (a root-first permutation of integers 0..14), basis (two distinct letters from P,T,V as a string, V=P xor T is validity), residual (boolean: XOR ideal before ROBDD), lag (integer 0,1 or 2: XOR previous lag positions of SAME bit-channel before ROBDD, lag 0 means identity). All transforms inverted after ROBDD. No markdown or extra text.""")])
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
    from exceptions import machine
    from dyck_opt import simulate
    from compare import abc,SAT
    from aig import sweep
    from itertools import product
    tt = [int(x,16) for x in json.loads((path/"compiled.json").read_text())]
    ideal = simulate(path/"ideal.control")
    def trial(name,order,basis,residual,lag,**metadata):
        if len(set(basis))!=2 or set(basis)-set("PTV") or lag not in (0,1,2) or type(residual)!=bool:
            raise ValueError("invalid proposal")
        data = [a^b for a,b in zip(tt,ideal)] if residual else tt
        encoded = []
        for a,b in zip(data[::2],data[1::2]):
            pair = dict(P=a,T=b,V=a^b)
            encoded.extend(pair[k] for k in basis)
        if lag:
            encoded = [v^encoded[i-2*lag] if i>=2*lag else v for i,v in enumerate(encoded)]
        g,values = bdd(15,encoded,order)
        if lag:
            for i in range(2*lag,len(values)):
                values[i] = g.xor(values[i],values[i-2*lag])
        outs = []
        for a,b in zip(values[::2],values[1::2]):
            pair = dict(zip(basis,[a,b]))
            other, = set("PTV")-set(basis)
            pair[other] = g.xor(a,b)
            outs.extend([pair["P"],pair["T"]])
        if residual:
            outs = [g.xor(a,b) for a,b in zip(outs,machine(g))]
        g,outs = sweep(g,outs)
        src = path/(name+".aag")
        dst = path/(name+"_sat.aag")
        g.write(src,outs)
        abc(src,dst,SAT)
        check = verify(dst,15,tt)
        if check["mismatches"] or verify(src,15,tt)["mismatches"]:
            raise ValueError(name)
        print(name,check["ands"],flush=True)
        return dict(**check,raw=len(g.nodes),order=order,basis=basis,residual=residual,lag=lag)
    results = {"llm":trial("llm",**candidate)}
    for basis,residual,lag in product(["PT","PV","TV"],[False,True],range(3)):
        name = f"control_{basis}{int(residual)}{lag}"
        results[name] = trial(name,list(reversed(range(15))),basis,residual,lag)
    (path/"encodings.json").write_text(json.dumps(results,indent=2))
