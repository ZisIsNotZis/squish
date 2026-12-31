# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = []
# ///
"""Exact sparse categorical readout for the frozen Dyck Transformer.

Each categorical feature contributes one exact integer class-score
difference.  Per feature, subtract a selected baseline coefficient and encode
only nonzero conditional deltas.  This makes the common offset a constant and
keeps the categorical case split sparse.  No sequence truth table is used in
construction.  The frozen model features and decimal weights come from dyck.py.
"""
import hashlib
import json
import resource
import time
from pathlib import Path

from aig import Graph, sweep, verify
from bench import truth
from dyck import load, features


OUT = Path("results/sparse_readout")
PAIRS = ((0, 1), (0, 2), (1, 2))


def add(g, left, right):
    carry = 0
    out = []
    for x, y in zip(left, right):
        t = g.xor(x, y)
        out.append(g.xor(t, carry))
        carry = g.mux(t, carry, x)
    return out


def add_words(g, words, width):
    """Balanced exact modulo-2**width sum of bit-vector words."""
    words = list(words)
    if not words:
        return [0] * width
    while len(words) > 1:
        words = [add(g, a, b) for a, b in zip(words[::2], words[1::2])] + (words[-1:] if len(words) % 2 else [])
    return words[0]


def pair_rows(h, weights, token, a, b):
    rows = []
    for feature, sequence in h.items():
        row = [(lit, weights[feature, str(key)][a] - weights[feature, str(key)][b])
               for key, lit in sequence[token].items()]
        if not row:
            raise ValueError(f"empty categorical feature {feature} at token {token}")
        rows.append((feature, row))
    return rows


def row_baseline(row, width):
    """Choose an exact category baseline minimizing signed delta bit work."""
    mask = (1 << width) - 1
    candidates = sorted({value for _, value in row})
    def cost(base):
        deltas = {value - base for _, value in row}
        return sum((delta & mask).bit_count() for delta in deltas), len(deltas), abs(base), base
    return min(candidates, key=cost)


def sparse_word(g, rows, width):
    """Return an exact categorical class-difference word."""
    low = sum(min(value for _, value in row) for _, row in rows)
    high = sum(max(value for _, value in row) for _, row in rows)
    if low < -(1 << (width - 1)) or high >= (1 << (width - 1)):
        raise ValueError("shared score-difference width is insufficient")
    mask = (1 << width) - 1
    constant = 0
    terms = []
    nonzero_categories = 0
    for _, row in rows:
        base = row_baseline(row, width)
        constant += base
        grouped = {}
        for lit, value in row:
            delta = value - base
            if delta:
                grouped.setdefault(delta, []).append(lit)
        word = [0] * width
        for delta, literals in grouped.items():
            active = literals[0]
            for lit in literals[1:]:
                active = g.or_(active, lit)
            nonzero_categories += len(literals)
            encoded = delta & mask
            for bit in range(width):
                if encoded >> bit & 1:
                    word[bit] = g.or_(word[bit], active)
        if any(word):
            terms.append(word)
    accumulator = [(constant >> bit) & 1 for bit in range(width)]
    total = add_words(g, [accumulator, *terms], width)
    return total, width, nonzero_categories, len(terms)


def classify_sparse(g, h, weights, token):
    # Compute two independent score differences. Their exact sum is the third
    # difference, reducing one full categorical multi-output accumulation.
    rows_by_pair = {pair: pair_rows(h, weights, token, *pair) for pair in PAIRS}
    bounds = [sum(max(abs(value) for _, value in row) for _, row in rows)
              for rows in rows_by_pair.values()]
    width = max(2, 1 + max(bounds).bit_length())
    diffs = {}
    stats = []
    for pair in ((0, 1), (1, 2)):
        word, _, nonzero, terms = sparse_word(g, rows_by_pair[pair], width)
        diffs[pair] = word
        stats.append(dict(pair=f"{pair[0]}-{pair[1]}", width=width,
                          nonzero_categories=nonzero, partial_words=terms))
    ft_word = add(g, diffs[0, 1], diffs[1, 2])
    fp, ft, pt = diffs[0, 1][-1], ft_word[-1], diffs[1, 2][-1]
    return [g.and_(fp, pt ^ 1), g.and_(ft, pt)], stats


def build(n,check_oracle=True):
    OUT.mkdir(parents=True, exist_ok=True)
    run, functions, weights, scale = load()
    start = time.perf_counter()
    g = Graph(n - 1)
    h = features(g, run, functions)
    feature_nodes = len(g.nodes)
    outputs = []
    readout_stats = []
    for token in range(1, n):
        bits, stats = classify_sparse(g, h, weights, token)
        outputs.extend(bits)
        readout_stats.append(stats)
    constructed = len(g.nodes)
    g, outputs = sweep(g, outputs)
    path = OUT / f"n{n}.aag"
    g.write(path, outputs)
    elapsed = time.perf_counter() - start

    if not check_oracle:
        return path
    labels_path = Path("models/dyck") / f"oracle{n}.txt"
    labels = labels_path.read_text(encoding="ascii").splitlines()
    if len(labels) != 1 << (n - 1):
        raise ValueError("oracle line count mismatch")
    expected = truth(n - 1, lambda bits: [
        int(character == label)
        for character in labels[sum(x << i for i, x in enumerate(bits))]
        for label in "PT"
    ])
    check = verify(path, n - 1, expected)
    if check["mismatches"]:
        raise ValueError(f"sparse readout rejected by oracle: {check}")
    baseline_path = Path(f"results/dyck{n}/build.json")
    structured_baseline = json.loads(baseline_path.read_text())["ands"]
    report = dict(
        n=n,
        assignments=1 << (n - 1),
        inputs=n - 1,
        outputs=len(outputs),
        scale=scale,
        feature_nodes_constructed=feature_nodes,
        nodes_constructed=constructed,
        ands=check["ands"],
        structured_baseline_ands=structured_baseline,
        reduction_vs_structured_percent=100.0 * (structured_baseline - check["ands"]) / structured_baseline,
        depth=check["depth"],
        mismatches=check["mismatches"],
        first=check["first"],
        elapsed_seconds=elapsed,
        peak_process_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        circuit_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        oracle_sha256=hashlib.sha256(labels_path.read_bytes()).hexdigest(),
        per_token=readout_stats,
        method="baseline-offset exact one-hot conditional partial sums, pairwise score differences",
    )
    (OUT / f"n{n}.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in (
        "n", "ands", "depth", "mismatches", "elapsed_seconds", "nodes_constructed", "circuit_sha256"
    )}, sort_keys=True), flush=True)


if __name__ == "__main__":
    import sys
    for size in map(int, sys.argv[1:] or (8, 16)):
        build(size)
