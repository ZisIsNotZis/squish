"""Record the model's exact response. Only a permutation reaches the compiler."""
import json
import time
import os
import urllib.request
from pathlib import Path
from bench import ROWS
from aig import bdd,verify

path = Path("results/linear")
payload = dict(model="default",temperature=0,max_tokens=2048,messages=[dict(role="user",content=f"""Invent a variable grouping heuristic for multi-output shared ROBDD synthesis of a fixed binary neuron layer. Inputs x0..x7 are bits. Output j is 1 iff row[j] dot x >= 1. Signed rows: {ROWS}. A complemented-edge multi-root ROBDD built in order 0..7 costs 93 AND gates after mux lowering; reverse costs 67. Give one new root-first variable order likely to beat both. Respond with one JSON object containing 'reason' (short explanation of a generalizable rule) and 'order' (list of 8 distinct integer indices).""")])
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
    order = candidate["order"]
    if not isinstance(order,list) or not all(type(i)==int for i in order):
        raise ValueError(order)
    expected = [int(x,16) for x in json.loads((path/"oracle.json").read_text())]
    g,outs = bdd(8,expected,order)
    g.write(path/"llm.aag",outs)
    check = verify(path/"llm.aag",8,expected)
    print(candidate,check)
    (path/"llm-check.json").write_text(json.dumps(dict(candidate=candidate,check=check),indent=2))
    if check["mismatches"]:
        raise ValueError(check)
