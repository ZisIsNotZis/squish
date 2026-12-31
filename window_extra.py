"""Complete the population with five boundary inputs and four removable gates."""
from collections import Counter
import json
from multiprocessing import Pool
import windows as w


def check(item):
    item['allowed'] = w.relation(item)
    item['reference'] = w.original(item)
    if w.trial(item,item['reference'])['ands']!=len(w.g.nodes):
        raise ValueError(item)
    return dict(window=item,control=w.solve(item))


if __name__=='__main__':
    if w.BASE not in ('unordered','paired','refined'):
        raise ValueError('only the smallest circuit')
    items = [item for item in w.candidates() if len(item['inner'])!=len(item['leaves'])]
    with Pool(6) as pool:
        rows = pool.map(check,items,chunksize=4)
    (w.ROOT/'extra.json').write_text(json.dumps(rows,separators=(',',':')))
    print(Counter(r['control']['status'] for r in rows))
