from functools import lru_cache
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hidden import load, split, search

@lru_cache(None)
def best(n, rows, depth):
    # Terminal one-gate certificate, as in the existing proof.
    terminal = len(search(n, rows, width=64))
    answer = (terminal, None)
    if depth == 0:
        return answer
    for j in range(n):
        branches, forced, extra, _ = split(n, rows, j)
        if not (forced and extra):
            continue
        a, _ = best(n-1, tuple(branches[0]), depth-1)
        b, _ = best(n-1, tuple(branches[1]), depth-1)
        value = 2 + min(a,b)
        if value > answer[0]:
            answer = (value, (j, branches))
    return answer

if __name__ == '__main__':
    rows = tuple(load(15))
    for d in range(1,6):
        val, choice = best(15, rows, d)
        print('depth', d, 'hidden', val, 'states', best.cache_info(), flush=True)
