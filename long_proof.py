#!/usr/bin/env python3
"""Z3 proof of the scalable dynamic-key attention state primitive.

The checker treats the implementation as an AIG and proves its transition
outputs against independent bit-vector equations for every reachable state.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import z3

from aig import Graph
from long_scale import step


def bv_from_bits(bits):
    """Build a bit-vector from little-endian Boolean literals."""
    words = [z3.If(x, z3.BitVecVal(1, 1), z3.BitVecVal(0, 1)) for x in bits]
    return z3.Concat(*reversed(words)) if len(words) > 1 else words[0]


def aig_booleans(g: Graph, input_bools):
    """Translate each AIG node into Z3 Bool, preserving complemented edges."""
    vals = [z3.BoolVal(False)] + list(input_bools)

    def lit(x):
        v = vals[x >> 1]
        return z3.Not(v) if x & 1 else v

    for a, b in g.nodes:
        vals.append(z3.And(lit(a), lit(b)))
    return lit


def prove_width(w: int, timeout_ms: int = 0):
    # Inputs are [count bits, age bits, hit], all little-endian by word.
    g = Graph(2 * w + 1)
    count_lits = g.inputs[:w]
    age_lits = g.inputs[w:2 * w]
    hit_lit = g.inputs[-1]
    new_count, new_age, take_self = step(g, count_lits, age_lits, hit_lit)
    outputs = [*new_count, *new_age, take_self]
    if len(new_count) != w or len(new_age) != w:
        raise ValueError(f"step returned count[{len(new_count)}], age[{len(new_age)}]; expected both words to have width {w}")

    inputs = [z3.Bool(f"x_{w}_{j}") for j in range(2 * w + 1)]
    input_vals = [z3.BoolVal(False)] + inputs
    lit = aig_booleans(g, inputs)
    c_bits, d_bits, hit = inputs[:w], inputs[w:2 * w], inputs[-1]
    c = bv_from_bits(c_bits)
    d = bv_from_bits(d_bits)
    i = z3.BitVec(f"i_{w}", w + 1)
    c_ext = z3.ZeroExt(1, c)
    d_ext = z3.ZeroExt(1, d)
    i_ext = i
    modulus_max = (1 << w) - 1

    # This is the exact reachable-state invariant before processing position i:
    # count <= i; an empty history has age=i; otherwise age is a positive
    # distance no larger than i-count+1. i ranges through the final consumed
    # position for a length 2^w stream. State updates are checked as w-bit
    # modular arithmetic; take_self uses widened mathematical arithmetic.
    valid = z3.And(
        z3.ULE(i, z3.BitVecVal(modulus_max, w + 1)),
        z3.ULE(c_ext, i_ext),
        z3.If(c == 0,
              d_ext == i_ext,
              z3.And(d != 0, z3.ULE(d_ext, i_ext - c_ext + 1))),
    )

    # Mathematical (w+1)-bit comparison explicitly avoids accidental wrap in
    # c+1. Equality is the tie case and must be awarded to the previous key.
    take_expected = z3.And(hit, z3.Or(c == 0, z3.ULT(c_ext + 1, d_ext)))
    c_next = c + z3.If(hit, z3.BitVecVal(1, w), z3.BitVecVal(0, w))
    d_next = z3.If(hit, z3.BitVecVal(1, w), d + 1)
    expected_bits = [z3.Extract(k, k, c_next) == 1 for k in range(w)]
    expected_bits += [z3.Extract(k, k, d_next) == 1 for k in range(w)]
    expected_bits += [take_expected]
    impl_bits = [lit(x) for x in outputs]
    diffs = [a != b for a, b in zip(impl_bits, expected_bits)]

    solver = z3.Solver()
    if timeout_ms:
        solver.set(timeout=timeout_ms)
    solver.add(valid, z3.Or(*diffs))
    started = time.perf_counter()
    result = solver.check()
    elapsed = time.perf_counter() - started
    if result != z3.unsat:
        detail = str(solver.model()) if result == z3.sat else solver.reason_unknown()
        raise AssertionError(f"w={w}: proof {result}; {detail}")
    return {
        "width": w,
        "stream_length": 1 << w,
        "reachable_state_encoding": "c<=i; c=0 => d=i; c>0 => 1<=d<=i-c+1; 0<=i<=2^w-1",
        "proved_outputs": {"count": "c + hit (w-bit)", "age": "1 if hit else d+1 (w-bit)", "take_self": "hit AND (c=0 OR unsigned(w+1)(c+1)<d)"},
        "tie_rule": "c+1 == d returns previous value (take_self=false)",
        "counterexample": None,
        "solver": "Z3 bit-vector/Boolean SAT",
        "solver_result": str(result),
        "solver_seconds": elapsed,
        "aig_ands": len(g.nodes),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--min-width", type=int, default=3)
    parser.add_argument("--max-width", type=int, default=14)
    parser.add_argument("--timeout-ms", type=int, default=0)
    parser.add_argument("--output", type=Path, default=Path("results/long/proof.json"))
    args = parser.parse_args()
    if not (3 <= args.min_width <= args.max_width <= 14):
        parser.error("widths must satisfy 3 <= min-width <= max-width <= 14")
    proofs = [prove_width(w, args.timeout_ms) for w in range(args.min_width, args.max_width + 1)]
    payload = {
        "status": "proved",
        "method": "independent Z3 translation of the returned AIG, checked against mathematical bit-vector transition equations under the stated reachable-state invariant",
        "widths": proofs,
        "scope": "dynamic-key count/age/self-selection primitive; does not prove the complete model circuit or the correctness of its value-state wiring",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps({"status": payload["status"], "widths": [p["width"] for p in proofs], "output": str(args.output)}))


if __name__ == "__main__":
    main()
