# /// script
# dependencies = ["z3-solver==4.15.4.0"]
# ///
"""Expose the exact boundary wires as extra outputs but keep optimization global."""
import hashlib, json, os, resource, subprocess, tempfile, time
from pathlib import Path
from aig import read, sweep, verify
from barriers import ROOT, SAT, ABC_DEFAULT, aag_to_aig, aig_to_aag, source, oracle
from dyck_opt import simulate


def run(n):
    folder = ROOT/f'n{n+1}'
    prev = json.loads((folder/'report.json').read_text())
    g,outs,live = source(n)
    if g.starts!=prev['starts'] or outs!=prev['outputs']:
        raise ValueError('source changed')
    target = oracle(n)
    report = {}
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        for mask in range(8):
            start = time.monotonic()
            cuts = prev['trials'][f'sat_{mask}']['cuts']
            pins = sorted({i for a,b in zip(cuts,cuts[1:]) if b!=4
                           for i in prev['segments'][f'{a}-{b}-sat']['exports']})
            # Same source and canonical output order as the uncut ABC job.
            public = prev['segments']['0-4-sat']['exports']
            order = sorted(set(public+pins))
            h,y = sweep(g,[2*i for i in order])
            h.write(p/'src.aag',y)
            ref = simulate(p/'src.aag')
            if mask:
                aag_to_aig(p/'src.aag',p/'src.aig')
                subprocess.run([ABC_DEFAULT,'-c',f'read_aiger {p}/src.aig; {SAT}; write_aiger -s {p}/dst.aig'],
                               check=True,timeout=180,stdout=subprocess.DEVNULL)
                dst = folder/f'pinned{mask}.aag'
                aig_to_aag(p/'dst.aig',dst)
            else:
                dst = folder/'0-4-sat.aag'
            full = verify(dst,n,ref)
            net,values = read(dst)
            mapping = dict(enumerate([0,*net.inputs]))
            mapping.update(zip(order,values,strict=True))
            final,o = sweep(net,[mapping[t//2]^(t&1) for t in outs])
            final.write(p/'trim.aag',o)
            trimmed = verify(p/'trim.aag',n,target)
            if full['mismatches'] or trimmed['mismatches']:
                raise ValueError(mask)
            report[mask] = dict(pins=len(pins),full=full,trimmed=trimmed,
                                sha256=hashlib.sha256(dst.read_bytes()).hexdigest(),
                                seconds=time.monotonic()-start)
    print(n,[(x['pins'],x['full']['ands'],x['trimmed']['ands']) for x in report.values()])
    (folder/'pinned.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    if os.getenv('PYTHONHASHSEED')!='0':
        raise SystemExit('Set PYTHONHASHSEED=0')
    for n in (7,15):
        run(n)
