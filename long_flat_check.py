"""Independently replay and certify every spatially flattened long AIG."""
from __future__ import annotations

import hashlib
import argparse
import json
import os
import resource
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SIZES = [8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096, 8192, 16384]
SOURCE_DIR = Path(os.getenv('SQUISH_SCALE_DIR', '_private/spatial/scale'))
FLAT_DIR = Path(os.getenv('SQUISH_FLAT_DIR', '_private/spatial/flat'))
MANIFEST = ROOT / 'results/long/flat.json'
RESULT = ROOT / 'results/long/flat_check.json'
EXE = Path('/tmp/squish-long-flat-check')
LIMIT = 2 * 1024**3


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def preexec() -> None:
    resource.setrlimit(resource.RLIMIT_AS, (LIMIT, LIMIT))
    if hasattr(os, 'sched_getaffinity'):
        cpus = sorted(os.sched_getaffinity(0))
        os.sched_setaffinity(0, {cpus[0]})


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--source-dir', type=Path, default=SOURCE_DIR)
    ap.add_argument('--flat-dir', type=Path, default=FLAT_DIR)
    ap.add_argument('--manifest', type=Path, default=MANIFEST)
    ap.add_argument('--result', type=Path, default=RESULT)
    ap.add_argument('--sizes', type=int, nargs='*', default=SIZES)
    args = ap.parse_args()
    sizes = args.sizes
    manifest = json.loads(args.manifest.read_text())
    entries = {int(x['tokens']): x for x in manifest['sizes']}
    if any(n not in entries for n in sizes):
        raise SystemExit('requested sizes are missing from flat.json')
    subprocess.run(['g++', '-O2', '-std=c++17', '-Wall', '-Wextra',
                    str(ROOT / 'long_flat_check.cpp'), '-o', str(EXE)], check=True)
    results = []
    for n in sizes:
        src = args.source_dir / f'{n}-best.net'
        aig = args.flat_dir / f'{n}.aig'
        entry = entries[n]
        if sha(src) != entry['source_sha256']:
            raise SystemExit(f'{n}: source .net hash differs from exporter manifest')
        if sha(aig) != entry['output_sha256']:
            raise SystemExit(f'{n}: AIG hash differs from exporter manifest')
        p = subprocess.run([str(EXE), str(src), str(aig),
                            str(entry['global_gates_before_sweep'])], check=True,
                           text=True, capture_output=True, preexec_fn=preexec)
        check = json.loads(p.stdout)
        for key in ('inputs', 'outputs', 'raw_gates',
                    'global_gates_before_sweep', 'live_gates'):
            if check[key] != entry[key]:
                raise SystemExit(f'{n}: replay {key}={check[key]} differs from manifest {entry[key]}')
        if check['max_rss_kib'] * 1024 > LIMIT:
            raise SystemExit(f'{n}: checker exceeded 2 GiB RSS limit')
        results.append({
            'tokens': n,
            'source': str(src),
            'source_sha256': entry['source_sha256'],
            'aig': str(aig),
            'aig_sha256': entry['output_sha256'],
            **check,
        })
        print(f"{n}: {check['live_gates']:,} ANDs certified; peak RSS {check['max_rss_kib'] / 1024:.1f} MiB", flush=True)
    output = {
        'method': 'independent replay of packed source .net using the specified deterministic structural hash, backward live-cone marking, and exact binary AIGER gate/output comparison',
        'scope': '12 circuits, every AND and every output, all inputs by structural identity',
        'resource_limits': {'address_space_bytes': LIMIT, 'cores': 1},
        'manifest_sha256': sha(args.manifest),
        'all_passed': True,
        'sizes': results,
    }
    args.result.parent.mkdir(parents=True, exist_ok=True)
    args.result.write_text(json.dumps(output, indent=2) + '\n')
    print(f'wrote {args.result}')


if __name__ == '__main__':
    main()
