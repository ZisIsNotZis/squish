#!/usr/bin/env python3
"""Exact three-input cut resynthesis for combinational ASCII AIGER.

The local search exhaustively minimizes AND count over AIG formulas (AND with
free complemented edges).  It emits proof-friendly truth-table certificates
for every changed root.  The global result is a heuristic composition of
locally exact rewrites, not a claim of globally minimum AIG size.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import aig


def truth_mask(n: int) -> int:
    return (1 << (1 << n)) - 1


def canon(tt: int, mask: int) -> tuple[int, int]:
    tt &= mask
    inv_tt = tt ^ mask
    return (tt, 0) if tt <= inv_tt else (inv_tt, 1)


def exact_library(n: int):
    """Return formula-minimal AIG expressions, one representative per function.

    Dynamic programming by AND count enumerates every binary AND formula.
    Complemented edges cost zero, so functions are stored modulo complement.
    The first discovery gives a minimum-size formula and its decomposition.
    """
    mask = truth_mask(n)
    raw_vars = []
    for i in range(n):
        t = sum(1 << x for x in range(1 << n) if (x >> i) & 1)
        raw_vars.append(t)
    # reps maps canonical truth tables to (cost, expression). Expressions are
    # ('v', i, polarity) or ('and', left, right, output polarity).
    reps: dict[int, tuple[int, tuple]] = {0: (0, ('const', 0))}
    for i, t in enumerate(raw_vars):
        key, pol = canon(t, mask)
        reps.setdefault(key, (0, ('v', i, pol)))
    by_cost: dict[int, set[int]] = {0: set(reps)}
    # Exhaustively grow formula classes until every complement class is found.
    # For three variables the measured maximum minimum formula cost is 9 ANDs.
    target_classes = 1 << ((1 << n) - 1)
    max_cost = 16 if n <= 3 else 0
    for cost in range(1, max_cost + 1):
        found: dict[int, tuple] = {}
        for ca in range(cost):
            cb = cost - 1 - ca
            for ka in by_cost.get(ca, ()):
                for kb in by_cost.get(cb, ()):
                    # Both polarities are legal at no additional cost.
                    for pa in (0, 1):
                        va = ka ^ (mask if pa else 0)
                        for pb in (0, 1):
                            vb = kb ^ (mask if pb else 0)
                            k, po = canon(va & vb, mask)
                            if k not in reps and k not in found:
                                found[k] = ('and', ka, pa, kb, pb, po)
        by_cost[cost] = set(found)
        for k, expr in found.items():
            reps[k] = (cost, expr)
        if len(reps) == target_classes:
            break
    if len(reps) != target_classes:
        raise RuntimeError(f"enumeration incomplete for {n} vars: {len(reps)}/{target_classes}")
    return reps, mask


LIBRARIES = {n: exact_library(n) for n in range(4)}


def synthesize(g: aig.Graph, expr, leaves: list[int], cache: dict) -> int:
    if expr[0] == 'const':
        return expr[1]
    if expr[0] == 'v':
        _, i, pol = expr
        return leaves[i] ^ pol
    _, ka, pa, kb, pb, po = expr
    key = (expr, tuple(leaves))
    if key in cache:
        return cache[key]
    # A library expression references child canonical functions. Resolve their
    # minimum formulas recursively via the global library table.
    n = len(leaves)
    reps, mask = LIBRARIES[n]
    def build(k):
        _, e = reps[k]
        return synthesize(g, e, leaves, cache)
    a = build(ka) ^ pa
    b = build(kb) ^ pb
    out = g.and_(a, b) ^ po
    cache[key] = out
    return out


def eval_lit(lit: int, vals: list[int], mask: int) -> int:
    return vals[lit // 2] ^ (mask if lit & 1 else 0)


def cut_for(root: int, nodes: list[tuple[int, int]], n_inputs: int, limit=3):
    """Greedily expand a root cone while its boundary has at most 3 leaves."""
    if root // 2 <= n_inputs:
        return [], {root // 2}, set()
    internal = {root // 2}
    boundary = set()
    def add_fanins(i):
        a, b = nodes[i - n_inputs - 1]
        for lit in (a, b):
            j = lit // 2
            if j == 0:
                continue
            if j in internal:
                continue
            if j <= n_inputs:
                boundary.add(j)
            else:
                boundary.add(j)
    add_fanins(root // 2)
    while True:
        choices = []
        for j in sorted(boundary, reverse=True):
            if j <= n_inputs:
                continue
            a, b = nodes[j - n_inputs - 1]
            replacement = {j for j in (a // 2, b // 2) if j != 0}
            new_boundary = (boundary - {j}) | replacement
            if len(new_boundary) <= limit:
                choices.append((len(new_boundary), j, new_boundary))
        if not choices:
            break
        _, j, nb = min(choices, key=lambda x: (x[0], -x[1]))
        boundary = nb
        internal.add(j)
    return sorted(boundary), boundary, internal


def process(src: Path, dst: Path, stats_path: Path | None = None):
    old, outputs = aig.read(src)
    n = len(old.inputs)
    old_count = len(old.nodes)
    # Truth table for each old node, over its chosen cut's leaf ordering.
    # Truth values are computed independently from the original graph.
    outg = aig.Graph(n)
    mapped = {0: 0, **{i: outg.inputs[i - 1] for i in range(1, n + 1)}}
    records = []
    total_removed = 0
    for i, (oa, ob) in enumerate(old.nodes, n + 1):
        root = 2 * i
        leaves, _, cone = cut_for(root, old.nodes, n)
        k = len(leaves)
        # Compute root truth table from the original AIG for all cut assignments.
        vals = [0] * (n + old_count + 1)
        leaf_set = set(leaves)
        for q in range(1, k + 1):
            vals[leaves[q - 1]] = sum(1 << x for x in range(1 << k) if (x >> (q - 1)) & 1)
        mask = truth_mask(k)
        # Evaluate only the cut cone in topological order.
        for j in range(n + 1, i + 1):
            if j in leaf_set:
                continue
            aa, bb = old.nodes[j - n - 1]
            vals[j] = eval_lit(aa, vals, mask) & eval_lit(bb, vals, mask)
        tt = eval_lit(root, vals, mask)
        # Default mapped original node.
        a, b = mapped[oa // 2] ^ (oa & 1), mapped[ob // 2] ^ (ob & 1)
        original = outg.and_(a, b)
        # Estimate local removed gates as nodes in the cut cone, excluding leaves.
        internal = [j for j in cone if j > n]
        reps, tmask = LIBRARIES[k]
        canon_tt, polarity = canon(tt, tmask)
        cost, expr = reps[canon_tt]
        leaves_mapped = [mapped[j] for j in leaves]
        candidate = synthesize(outg, expr, leaves_mapped, {}) ^ polarity
        use_candidate = cost < len(internal)
        mapped[i] = candidate if use_candidate else original
        if use_candidate:
            total_removed += len(internal) - cost
            records.append({"root": i, "cut": leaves, "truth_table_hex": hex(tt),
                            "formula_and_optimum": cost, "cone_internal_and": len(internal),
                            "removed": len(internal) - cost})
    new_outputs = [mapped[o // 2] ^ (o & 1) for o in outputs]
    # Rebuild from reachable gates to discard superseded original structures.
    compact = aig.Graph(n)
    remap = {0: 0, **{old_lit: compact.inputs[j] for j, old_lit in enumerate(outg.inputs)}}
    def copy_lit(lit):
        base = lit & ~1
        if base not in remap:
            idx = base // 2 - n - 1
            a, b = outg.nodes[idx]
            remap[base] = compact.and_(copy_lit(a), copy_lit(b))
        return remap[base] ^ (lit & 1)
    compact_outputs = [copy_lit(x) for x in new_outputs]
    compact.write(dst, compact_outputs)
    result = {"input": str(src), "output": str(dst), "inputs": n,
              "outputs": len(outputs), "original_ands": old_count,
              "result_ands": len(compact.nodes), "locally_removed_estimate": total_removed,
              "changed_roots": len(records), "method": "exhaustive 3-input AIG formula enumeration",
              "local_optima_are_formula_optima": True, "global_optimum_claimed": False,
              "rewrites": records}
    if stats_path:
        stats_path.write_text(json.dumps(result, indent=2) + "\n")
    return result


def self_test():
    # Every 3-input truth function is covered by exhaustive formula enumeration.
    reps, mask = LIBRARIES[3]
    assert len(reps) == 128
    costs = [cost for cost, _ in reps.values()]
    assert max(costs) == 9
    assert sorted(costs).count(9) == 1
    # Check that each enumerated representative reconstructs its truth table.
    testg = aig.Graph(3)
    leaves = testg.inputs
    for tt, (_, expr) in reps.items():
        got_lit = synthesize(testg, expr, leaves, {})
        mask0, vars0 = aig.tables(3)
        vals0 = [0, *vars0]
        for a, b in testg.nodes:
            vals0.append((vals0[a // 2] ^ (mask0 if a & 1 else 0)) &
                         (vals0[b // 2] ^ (mask0 if b & 1 else 0)))
        got_tt = vals0[got_lit // 2] ^ (mask0 if got_lit & 1 else 0)
        assert got_tt == tt, (hex(tt), hex(got_tt))
    assert reps[canon(0b01101001, mask)[0]][0] == reps[canon(0b10010110, mask)[0]][0]
    # Known local identities and costs.
    def cost(tt): return reps[canon(tt, mask)[0]][0]
    assert cost(0) == 0
    assert cost(0b11111111) == 0
    # x0 XOR x1 over 3 truth-table dimensions needs three AND nodes.
    xor01 = sum(1 << x for x in range(8) if ((x & 1) != ((x >> 1) & 1)))
    assert cost(xor01) == 3, cost(xor01)
    # Serialize and round-trip a tiny multi-output circuit, then check exact truth.
    g = aig.Graph(3)
    x, y, z = g.inputs
    t = g.xor(x, y)
    u = g.and_(t, z)
    p = Path('/tmp/squish-exact-selftest.aag')
    g.write(p, [u, t ^ 1])
    result = process(p, p.with_suffix('.out.aag'))
    assert result['outputs'] == 2
    got = aig.verify(p.with_suffix('.out.aag'), 3,
                     [sum(1 << q for q in range(8) if (((q & 1) != ((q >> 1)&1)) and ((q>>2)&1))),
                      sum(1 << q for q in range(8) if not ((q & 1) != ((q >> 1)&1)))])
    assert got['mismatches'] == 0, got
    p.unlink(missing_ok=True)
    p.with_suffix('.out.aag').unlink(missing_ok=True)
    return {"three_input_complement_classes": len(reps),
            "max_three_input_formula_ands": max(costs),
            "functions_reconstructed": "all 128 complement classes",
            "xor_and_optimum": cost(xor01),
            "mult_output_roundtrip": "pass"}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('input', nargs='?')
    ap.add_argument('output', nargs='?')
    ap.add_argument('--stats', type=Path)
    ap.add_argument('--self-test', action='store_true')
    args = ap.parse_args()
    if args.self_test:
        print(json.dumps(self_test(), indent=2))
        return
    if not args.input or not args.output:
        ap.error('input and output paths are required unless --self-test is used')
    result = process(Path(args.input), Path(args.output), args.stats)
    print(json.dumps({k: v for k, v in result.items() if k != 'rewrites'}, indent=2))


if __name__ == '__main__':
    main()
