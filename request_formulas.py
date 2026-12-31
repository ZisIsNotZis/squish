"""One fixed, independent request per design brief. No execution of returned code."""
from concurrent.futures import ThreadPoolExecutor
import json, time, hashlib, sys
from pathlib import Path
from formulas import ROOT, PROMPT, IDEAS, SEED
from chat_api import chat_completion

PRIVATE = Path('_private/formulas')
PRIVATE.mkdir(exist_ok=True,parents=True)
settings = dict(model='default',temperature=0,max_tokens=6144)


def sample(item):
    i,idea = item
    path = PRIVATE/f'{i}.json'
    payload = dict(**settings,messages=[dict(role='user',content=PROMPT+' '+idea)])
    if not path.exists():
        start = time.monotonic()
        reply = chat_completion(json.dumps(payload).encode())
        path.write_text(json.dumps(dict(payload=payload,reply=reply,seconds=time.monotonic()-start)))
    data = json.loads(path.read_text())
    if data['payload']!=payload:
        raise ValueError("stale cache")
    reply = data['reply']
    choice = reply['choices'][0]
    text = choice['message']['content'] or ''
    try:
        rule = json.loads(text[text.index('{'):text.rindex('}')+1])
    except ValueError:
        rule = None
    return rule,dict(idea=idea,model=reply.get('model'),usage=reply.get('usage'),seconds=data['seconds'],
                     finish=choice['finish_reason'],content_sha256=hashlib.sha256(text.encode()).hexdigest())


if __name__=='__main__':
    feedback = '--feedback' in sys.argv
    if feedback:
        PRIVATE = PRIVATE/'feedback'
        PRIVATE.mkdir(exist_ok=True)
        prior = json.loads((ROOT/'rules.json').read_text())
        failures = ["Wrong even on all opens at step 2.", "First close incorrectly outputs T.",
                    "5 initial bits but 8 updates.", "12 initial bits so s12 is undefined."]
        IDEAS = [idea + " Previous failed design: " + json.dumps(prior[f'default{i}']) +
                 " Failure: " + failures[i] + " Instead optimize this VERIFIED reference: " +
                 json.dumps(SEED) + " s2..s8 encode valid height >= index; after reaching 8, at most 7 steps remain. Improve sharing or simplify. Preserve semantics. Return the entire rule."
                 for i,idea in enumerate(IDEAS)]
    with ThreadPoolExecutor(4) as pool:
        samples = list(pool.map(sample,enumerate(IDEAS)))
    ROOT.mkdir(exist_ok=True,parents=True)
    prefix = 'feedback' if feedback else 'default'
    (ROOT/('feedback.json' if feedback else 'rules.json')).write_text(json.dumps({f'{prefix}{i}':s[0] for i,s in enumerate(samples)},indent=2))
    (ROOT/('feedback_requests.json' if feedback else 'requests.json')).write_text(json.dumps(dict(settings=settings,samples=[s[1] for s in samples]),indent=2))
