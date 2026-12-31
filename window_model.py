"""Blind model proposals with one counterexample-guided retry. Offline by default."""
import argparse, hashlib, json, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import windows as w
from chat_api import chat_completion

CASES = {'reverse_sat':[0,12,13,17], 'unordered':[0,1]}
SETTINGS = dict(model='default',temperature=0,max_tokens=4096)
PROMPT = """Optimize a real two-output Boolean subcircuit after ABC and SAT sweeping. Negative integer means NOT. Input wires 1 through {n}. Gate j (one-based) creates wire {n}+j = AND of its two signed input wires; only use earlier wires. Two ordered signed output wires select the results. Original circuit: {ref}. Use at most {budget} ANDs. Free inversion and fanout. Only rows below constrain you, all others are don't-care. Each line is input bits in order 1 to {n}, colon, then the allowed two-bit output strings separated by spaces. Find a shared factoring. Return only JSON with keys gates (list of pairs of signed nonzero integers) and out (two signed nonzero integers), or {{"unsat":true}} if impossible. No prose.
{rows}"""


def prompt(c):
    n = len(c['leaves'])
    rows = []
    for j,allowed in enumerate(c['allowed']):
        if len(allowed)<4:
            rows.append(format(j,f'0{n}b')[::-1]+': '+' '.join(format(v,'02b')[::-1] for v in allowed))
    return PROMPT.format(n=n,ref=json.dumps(c['reference']),budget=len(c['inner'])-1,rows='\n'.join(rows))


def assess(c,expr):
    if expr=={'unsat':True}:
        return {'claim':'unsat'}
    result = w.trial(c,expr)
    if 'ands' in result:
        result['within_budget'] = len(expr['gates'])<len(c['inner'])
    return result


def sample(i):
    c = cuts[i]
    messages = [dict(role='user',content=prompt(c))]
    rows = []
    for k in range(2):
        path = private/f'{i}-{k}.json'
        payload = dict(**SETTINGS,messages=messages)
        if not path.exists():
            start = time.monotonic()
            reply = chat_completion(json.dumps(payload).encode())
            path.write_text(json.dumps(dict(payload=payload,reply=reply,seconds=time.monotonic()-start)))
        data = json.loads(path.read_text())
        if data['payload']!=payload:
            raise ValueError('cache mismatch')
        reply = data['reply']
        choice = reply['choices'][0]
        raw = choice['message']['content'] or ''
        try:
            expr = json.loads(raw[raw.index('{'):raw.rindex('}')+1])
        except ValueError:
            expr = None
        result = assess(c,expr)
        rows.append(dict(proposal=expr,result=result,seconds=data['seconds'],model=reply.get('model'),
                         usage=reply.get('usage'),finish=choice['finish_reason'],
                         digest=hashlib.sha256(raw.encode()).hexdigest()))
        if result.get('within_budget'):
            break
        feedback = 'Try an alternative factoring. Check every constrained row and the gate budget.'
        if result.get('error')=='counterexample':
            feedback += ' Failed input '+format(result['row'],f"0{len(c['leaves'])}b")[::-1]+' produced '+format(result['got'],'02b')[::-1]+'.'
        elif 'error' in result:
            feedback += ' Rejected: '+result['error']
        messages.extend([dict(role='assistant',content=raw),dict(role='user',content=feedback)])
    return str(i),rows


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--request',action='store_true')
    args = parser.parse_args()
    cuts = json.loads((w.ROOT/'cuts.json').read_text())
    path = w.ROOT/'proposals.json'
    if args.request:
        private = Path('_private/windows')/w.BASE
        private.mkdir(exist_ok=True,parents=True)
        with ThreadPoolExecutor(4) as pool:
            results = dict(pool.map(sample,CASES[w.BASE]))
        path.write_text(json.dumps(results,indent=2))
    results = json.loads(path.read_text())
    if set(results)!=set(map(str,CASES[w.BASE])):
        raise ValueError('case set')
    for key,rows in results.items():
        for row in rows:
            if assess(cuts[int(key)],row['proposal'])!=row['result']:
                raise ValueError(key)
        print(w.BASE,key,[r['result'] for r in rows])
