#!/usr/bin/env python3
"""Derive an output-dependency AIG lower bound from the exact Dyck-1 table.

This uses a different argument from output counting alone.  After charging one
AND node for each distinct non-input output function, ask whether the outputs
can be built in a topological order using only input functions and already
built output functions.  Then allow one arbitrary extra node and exhaustively
check whether it could break the dependency deadlock.  For the pinned 15-bit
Dyck-1 classifier, even that relaxation fails, proving at least 23 ANDs.
"""
from __future__ import annotations

import hashlib
import itertools
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
ORACLE = ROOT / "models/dyck/oracle16.txt"
CERTIFICATE = ROOT / "results/dyck16/certificate.json"
OUT = ROOT / "results/restriction_alt"


def canonical(table: int, mask: int) -> int:
    table &= mask
    return min(table, table ^ mask)


def input_tables(n: int) -> tuple[int, list[int]]:
    assignments = 1 << n
    mask = (1 << assignments) - 1
    return mask, [sum(1 << x for x in range(assignments) if (x >> i) & 1)
                  for i in range(n)]


def gate_class(a: int, b: int, mask: int) -> int:
    """AIG AND of freely complemented edge classes, modulo output complement."""
    return canonical(a & b, mask)


def one_gate_results(available: set[int], mask: int) -> set[int]:
    """All modulo-complement functions of one AND over available signal classes."""
    result = set()
    signals = sorted(available)
    for i, a in enumerate(signals):
        for b in signals[i:]:
            for aa in (a, a ^ mask):
                for bb in (b, b ^ mask):
                    result.add(gate_class(aa, bb, mask))
    return result


def closure(targets: set[int], initial: set[int], mask: int) -> dict:
    """Repeatedly add every target representable by one gate from known signals."""
    known = set(initial)
    pending = set(targets) - known
    rounds = []
    while pending:
        generated = one_gate_results(known, mask) & pending
        if not generated:
            break
        rounds.append(sorted(generated))
        known.update(generated)
        pending.difference_update(generated)
    return {"rounds": [[hex(x) for x in row] for row in rounds],
            "built": len(set(targets) - pending),
            "remaining": [hex(x) for x in sorted(pending)], "complete": not pending}


def model_tables() -> tuple[int, list[int], list[str], str]:
    data = ORACLE.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    cert = json.loads(CERTIFICATE.read_text())
    if sha != cert["oracle_sha256"]:
        raise ValueError("oracle table differs from the certified model table")
    labels = data.decode("ascii").splitlines()
    n = 15
    if len(labels) != 1 << n or any(len(row) != n or set(row) - set("FPT") for row in labels):
        raise ValueError("expected the complete 15-position F/P/T table")
    outputs = []
    for position in range(n):
        for label in "PT":
            outputs.append(sum(1 << assignment for assignment, row in enumerate(labels)
                               if row[position] == label))
    return (1 << (1 << n)) - 1, outputs, labels, sha


def analyze() -> dict:
    mask, outputs, labels, oracle_sha = model_tables()
    cert = json.loads(CERTIFICATE.read_text())
    n = 15
    inputs = [sum(1 << x for x in range(1 << n) if (x >> i) & 1) for i in range(n)]
    input_classes = {canonical(0, mask)} | {canonical(x, mask) for x in inputs}
    output_classes = {canonical(x, mask) for x in outputs}
    targets = output_classes - input_classes
    if len(output_classes) != 23 or len(targets) != 21:
        raise ValueError((len(output_classes), len(targets)))

    direct = closure(targets, input_classes, mask)

    # In a circuit with just one node beyond the 21 nodes needed by target
    # classes, that extra node is itself one AIG AND.  Its fanins can only be
    # input classes or target classes.  Allow every target class as a fanin,
    # even if its actual gate would occur later.  This deliberately relaxes
    # acyclicity and therefore makes a failure a sound impossibility result.
    all_signal_classes = input_classes | output_classes
    helper_classes = one_gate_results(all_signal_classes, mask)
    target_ids = {target: i for i, target in enumerate(sorted(targets))}
    helper_ids = {helper: i for i, helper in enumerate(sorted(helper_classes))}
    helper_reports = []
    best_built = -1
    best_helpers = []
    complete_helpers = []
    for helper in sorted(helper_classes):
        relaxed = closure(targets, input_classes | {helper}, mask)
        record = {"helper_id": helper_ids[helper], "built_target_classes": relaxed["built"],
                  "remaining_count": len(relaxed["remaining"]),
                  "remaining_target_ids": sorted(target_ids[int(x, 16)]
                                                  for x in relaxed["remaining"]),
                  "complete": relaxed["complete"]}
        helper_reports.append(record)
        if relaxed["built"] > best_built:
            best_built, best_helpers = relaxed["built"], [helper]
        elif relaxed["built"] == best_built:
            best_helpers.append(helper)
        if relaxed["complete"]:
            complete_helpers.append(helper)

    if complete_helpers:
        raise ValueError("one-helper relaxation did not establish a stronger bound")
    if best_built != 3:
        raise ValueError(f"unexpected one-helper closure maximum {best_built}")
    upper = cert["stages"]["round16_compress"]
    upper_path = ROOT / "results/dyck16/round16_compress.aag"
    if (upper["mismatches"] != 0 or upper["ands"] != 1068 or
            hashlib.sha256(upper_path.read_bytes()).hexdigest() != upper["sha256"]):
        raise ValueError("expected the certified 1068-gate exact upper-bound witness")
    # Independent small exact check: a chain of two output functions x&y and
    # (x&y)&z must be found by closure in exactly two target-gate rounds.
    small_mask, small_inputs = input_tables(3)
    x, y, z = small_inputs
    small_first = canonical(x & y, small_mask)
    small_second = canonical((x & y) & z, small_mask)
    small = closure({small_first, small_second},
                    {canonical(0, small_mask), *(canonical(q, small_mask) for q in small_inputs)},
                    small_mask)
    if not small["complete"] or small["built"] != 2:
        raise ValueError("small chain sanity check failed")

    report = {
        "model": "pinned Dyck-1, n=15 input bits, 30 output bits (P/T encoding)",
        "oracle_sha256": oracle_sha,
        "assignment_count": 1 << n,
        "output_count": len(outputs),
        "distinct_output_classes_mod_complement": len(output_classes),
        "classes_already_primary_inputs_or_constants": len(output_classes & input_classes),
        "distinct_noninput_output_classes": len(targets),
        "baseline_lower_bound": len(targets),
        "baseline_closure": direct,
        "one_extra_gate_candidates_exhausted": len(helper_classes),
        "helper_may_be_any_and_of_input_or_output_classes": True,
        "helper_outputs_polarities_free": True,
        "acyclicity_relaxed_for_helper_fanins": True,
        "maximum_targets_reachable_with_one_helper": best_built,
        "number_of_helpers_reaching_that_maximum": len(best_helpers),
        "helpers_completing_all_targets": len(complete_helpers),
        "target_class_ids_sorted_by_truth_table": [hex(x) for x in sorted(targets)],
        "helper_exhaustion": helper_reports,
        "strict_lower_bound": len(targets) + 2,
        "certified_upper_bound": upper["ands"],
        "upper_bound_witness": "results/dyck16/round16_compress.aag",
        "upper_bound_sha256": upper["sha256"],
        "small_chain_sanity": {"expected_target_gates": 2, "closure": small},
        "argument": [
            "Every distinct non-input output truth function modulo complement needs a distinct AIG AND node.",
            "There are 21 such functions, so 21 nodes are mandatory.",
            "With at most 22 nodes, only one node can remain beyond those output representatives.",
            "That node's function must be one AND of signals whose classes are inputs or output functions.",
            "Exhaustive relaxed closure over every such possible helper still leaves at least 18 output classes unbuilt.",
            "Therefore 22 nodes cannot implement the vector function, and at least 23 are required."
        ],
        "limitations": [
            "This is an exact lower bound for the frozen 15-bit classifier truth table.",
            "It does not prove the best known 1068-gate implementation is globally optimal."
        ],
        "max_closure_example_helper_id": helper_ids[best_helpers[0]] if best_helpers else None,
        "output_class_to_positions": {
            hex(c): [i for i, t in enumerate(outputs) if canonical(t, mask) == c]
            for c in sorted(output_classes)
        },
    }
    return report


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report = analyze()
    (OUT / "proof.json").write_text(json.dumps(report, indent=2) + "\n")
    (OUT / "proof.md").write_text(render(report))
    print(json.dumps({k: report[k] for k in (
        "distinct_output_classes_mod_complement", "distinct_noninput_output_classes",
        "baseline_lower_bound", "one_extra_gate_candidates_exhausted",
        "maximum_targets_reachable_with_one_helper", "helpers_completing_all_targets",
        "strict_lower_bound")}, indent=2))


def render(r: dict) -> str:
    return f'''# Dyck-1 AIG strict lower bound

The exact 15-bit model table has SHA-256 `{r['oracle_sha256']}`. Its 30 output bits produce **{r['distinct_output_classes_mod_complement']}** distinct Boolean functions modulo complementation. **{r['classes_already_primary_inputs_or_constants']}** classes are already primary inputs or constants, leaving **{r['distinct_noninput_output_classes']}** distinct non-input output functions.

Each distinct non-input output function needs its own AND node in an AIG, since an AIG edge can complement a node at no cost but cannot turn one node into a different truth function. This gives the existing lower bound of **{r['baseline_lower_bound']}** gates.

## Why 22 gates cannot suffice

Assume a circuit has at most 22 gates. Twenty-one distinct nodes are already required to produce the 21 non-input output classes, leaving at most one additional node. Call its truth function `h`.

Every AIG node is an AND of two possibly complemented signals. With only this one extra node, its fanins can only have classes among primary inputs and output functions. We enumerate every possible `h` from all such pairs. For each one, we give `h` to the circuit for free, along with all primary inputs, then repeatedly add every output class that is one AND of currently available signals. Giving `h` for free and allowing all output classes as possible fanins when enumerating it relaxes the real acyclic problem, so failure here rules out every real 22-gate circuit.

The exact search exhausts **{r['one_extra_gate_candidates_exhausted']}** possible helper functions. Its best case builds only **{r['maximum_targets_reachable_with_one_helper']}** of 21 target classes. No helper completes the set. Therefore 22 gates are impossible and the strict lower bound is **{r['strict_lower_bound']} AND gates**.

The small sanity check recovers the exact two-gate dependency chain `x AND y`, then `(x AND y) AND z`.

This bound applies to the frozen oracle table. It leaves a large gap to the current {r['certified_upper_bound']}-gate upper bound and makes no global-optimality claim.
'''


if __name__ == "__main__":
    main()
