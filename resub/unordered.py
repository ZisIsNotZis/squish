"""Search all acyclic divisors outside each removable cone, up to two new ANDs."""
from collections import Counter
from pathlib import Path
import json, resource, sys, time
import numpy as np
import multiprocessing as mp
from run import oracle
from aig import Graph, read, tables, verify, sweep


def scan(g, outputs, early=False, limit=None, shard=0, parts=1, partial=False):
    n = len(g.inputs)
    mask, inputs = tables(n)
    gates = dict(enumerate(g.nodes, n+1))
    values = []
    for x in [0, *inputs]:
        values.extend((x, mask ^ x))
    uses = Counter(o//2 for o in outputs)
    users = [set() for _ in range(n+1+len(g.nodes))]
    for i, (a,b) in gates.items():
        v = values[a] & values[b]
        values.extend((v, mask ^ v))
        for t in (a,b):
            uses[t//2] += 1
            users[t//2].add(i)
    width = (1 << n)//8
    data = np.frombuffer(b''.join(v.to_bytes(width,'little') for v in values), dtype=np.uint8)
    bits = np.unpackbits(data.reshape(len(values),width),axis=1,bitorder='little')
    rows = [int.from_bytes(r,'little') for r in np.packbits(bits,axis=0,bitorder='little').T.copy()]
    del bits, data

    def select(pool, on, off):
        # Any failed assignment eliminates all wires with the same wrong bit.
        while pool:
            t = (pool & -pool).bit_length()-1
            bad = on & values[t^1]
            if bad:
                pool &= rows[(bad & -bad).bit_length()-1]
                continue
            bad = off & values[t]
            if bad:
                pool &= ~rows[(bad & -bad).bit_length()-1]
                continue
            yield t
            pool ^= 1 << t

    stats = Counter()
    hits = []
    for root in list(reversed(gates))[shard::parts]:
        cascade = [root]
        removed = Counter()
        for k in cascade:
            for t in gates[k]:
                j = t//2
                removed[j] += 1
                if j > n and removed[j] == uses[j]:
                    cascade.append(j)
        changed = {root}
        queue = [root]
        for j in queue:
            for k in users[j] - changed:
                changed.add(k)
                queue.append(k)
        flipped = {root: values[2*root+1]}
        def get(t):
            return flipped[t//2] ^ (mask if t&1 else 0) if t//2 in flipped else values[t]
        for k in sorted(changed - {root}):
            a,b = gates[k]
            flipped[k] = get(a) & get(b)
        care = 0
        for o in outputs:
            care |= get(o) ^ values[o]
        on, off = care & values[2*root], care & values[2*root+1]
        pool = (1 << (2*root if early else len(values))) - 1
        for j in changed if partial else changed.union(cascade):
            pool &= ~(3 << (2*j))

        # A reused internal signal retains its entire fan-in inside the
        # removable cone. Count the union, even for reconvergent paths.
        keep = {}
        if partial:
            cone = set(cascade)
            for i in sorted(cone):
                a,b = gates[i]
                keep[i] = (1 << i) | keep.get(a//2,0) | keep.get(b//2,0)
        def fits(pins,cost):
            live = 0
            for pin in pins:
                live |= keep.get(pin//2,0)
            return len(cascade)-live.bit_count()-cost
        def match():
            stats['roots'] += 1
            wire = next(select(pool,on,off),None)
            if wire is not None:
                return [wire]
            if len(cascade)<2:
                return
            stats['one'] += 1
            phases = [(on,off),(off,on)]
            for p,(pos,neg) in enumerate(phases):
                for a in select(pool,pos,0):
                    if partial and fits([a],1)<=0:continue
                    for b in select(pool & ((1<<a)-1),pos,neg & values[a]):
                        if not partial or fits([a,b],1)>0:
                            return [a,b,p]
            if len(cascade)<3:
                return
            stats['two'] += 1
            for p,(pos,neg) in enumerate(phases):
                seen = set()
                for a in select(pool,pos,0):
                    rest = neg & values[a]
                    retained = keep.get(a//2,0)
                    if partial and retained.bit_count()+2>=len(cascade):continue
                    key = (rest,retained) if partial else rest
                    if key in seen or rest == neg:
                        continue
                    if limit and len(seen)>=limit:
                        stats['truncated'] += 1
                        break
                    seen.add(key)
                    stats['remainders'] += 1
                    for inv,(ones,zeros) in enumerate(((pos,rest),(rest,pos))):
                        for b in select(pool,ones,0):
                            left = zeros & values[b]
                            if left == zeros:
                                continue
                            for c in select(pool & ((1<<b)-1),ones,left):
                                if not partial or fits([a,b,c],2)>0:
                                    return [a,b,c,inv,p]
        result = match()
        if result:
            hits.append(dict(root=root,expr=result,care=care.bit_count(),saved=fits(result[:1+len(result)//2],len(result)//2)))
    return dict(stats=dict(stats),hits=hits)


def replace(g,outputs,edits):
    active = set()
    h = Graph(len(g.inputs))
    memo = dict(enumerate([0,*h.inputs]))
    def copy(t):
        i = t//2
        if i not in memo:
            if i in active:
                raise ValueError("cycle")
            active.add(i)
            if i in edits:
                e = edits[i]
                v = copy(e[0])
                if len(e)==3:
                    v = h.and_(v,copy(e[1])) ^ e[2]
                elif len(e)==5:
                    v = h.and_(v,h.and_(copy(e[1]),copy(e[2])) ^ e[3]) ^ e[4]
            else:
                a,b = g.nodes[i-len(g.inputs)-1]
                v = h.and_(copy(a),copy(b))
            active.remove(i)
            memo[i] = v
        return memo[i] ^ (t&1)
    return sweep(h,[copy(o) for o in outputs])


def parallel(g,outputs,early,limit,partial=False):
    workers = 10
    with mp.Pool(workers) as pool:
        parts = pool.starmap(scan,[(g,outputs,early,limit,i,workers,partial) for i in range(workers)])
    hits = [hit for part in parts for hit in part['hits']]
    return dict(stats=dict(sum((Counter(p['stats']) for p in parts),Counter())),
                hits=sorted(hits,key=lambda h:-h['root']))


def run(src,folder):
    folder.mkdir(parents=True,exist_ok=True)
    n = len(read(src)[0].inputs)
    expected = oracle(n)
    log = folder/'report.json'
    report = []
    step = 0
    while True:
        check = verify(src,n,expected)
        if check['mismatches']:
            raise ValueError(check)
        g,outputs = read(src)
        for early,limit in ([(True,24),(True,None),(False,24)] if not report else []) + [(False,None)]:
            start = time.perf_counter()
            result = (parallel if n==15 else scan)(g,outputs,early,limit)
            report.append(dict(source=str(src),check=check,early=early,limit=limit,**result,
                               seconds=time.perf_counter()-start,
                               peak_KiB=resource.getrusage(resource.RUSAGE_CHILDREN if n==15 else resource.RUSAGE_SELF).ru_maxrss or None))
            print(src,early,limit,result['stats'],len(result['hits']),flush=True)
        if not result['hits']:
            log.write_text(json.dumps(report,indent=2))
            break
        edits = {}
        trials = []
        best = check['ands']
        # Replay the original four single-edit passes, then try compatible batches.
        for hit in sorted(result['hits'],key=lambda h:-h['saved']):
            root = hit['root']
            trial = dict(edits)
            trial[root] = hit['expr']
            try:
                h,outs = replace(g,outputs,trial)
            except ValueError as exc:
                if str(exc)!='cycle':
                    raise
                trials.append(dict(root=root,cycle=True))
                continue
            tmp = folder/'trial.tmp'
            h.write(tmp,outs)
            score = verify(tmp,n,expected)
            accepted = not score['mismatches'] and score['ands'] < best
            trials.append(dict(root=root,accepted=accepted,**score))
            if accepted:
                edits = trial
                best = score['ands']
                step += 1
                src = folder/f"step{step}.aag"
                tmp.replace(src)
                if step<=4:
                    break
            else:
                tmp.unlink()
        if not edits:
            raise ValueError(trials)
        report[-1]['trials'] = trials
        log.write_text(json.dumps(report,indent=2))


if __name__ == '__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
