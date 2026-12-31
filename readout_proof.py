#!/usr/bin/env python3
"""Exact finite-domain audit of the frozen categorical readout."""
import csv
import hashlib
import json
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEIGHTS = ROOT / "models/dyck/dyck1_weights.csv"
FEATURES = ROOT / "results/internal/all_bits.json"
FEATURE_CERTIFICATE = ROOT / "results/internal/independent.json"
FEATURE_CHECKER = ROOT / "check_features.py"
AAG = ROOT / "results/internal/all_raw.aag"
MODEL_SOURCE = ROOT / "models/dyck/dyck1.py"
ORACLE_GENERATOR = ROOT / "models/dyck/oracle.py"
OUT = ROOT / "results/readout_proof.json"
ORACLES = {n: ROOT / f"models/dyck/oracle{n}.txt" for n in (8, 16)}
CLASSES = ("F", "P", "T")
PINNED_MODEL_SHA256 = "d34f5262e145a91729c9aeca6cbec8f752e8b6815f4d9c2c796b9d62ec31f45a"


def lit_value(lit, values, full):
    v = values[lit >> 1]
    return full ^ v if lit & 1 else v


def truth_table(path, n):
    lines = path.read_text().splitlines()
    head = lines[0].split()
    assert head[0] == "aag"
    _, m, ni, nl, no, na = head
    m, ni, nl, no, na = map(int, (m, ni, nl, no, na))
    assert ni == n and nl == 0
    p = 1
    inputs = list(map(int, lines[p:p+ni])); p += ni
    outputs = list(map(int, lines[p:p+no])); p += no
    full = (1 << (1 << n)) - 1
    values = [0] * (m + 1)
    for i, lit in enumerate(inputs):
        values[lit >> 1] = sum(1 << x for x in range(1 << n) if (x >> i) & 1)
    for row in lines[p:p+na]:
        lhs, a, b = map(int, row.split())
        values[lhs >> 1] = lit_value(a, values, full) & lit_value(b, values, full)
    return [lit_value(x, values, full) for x in outputs], full


def main():
    if hashlib.sha256(MODEL_SOURCE.read_bytes()).hexdigest() != PINNED_MODEL_SHA256:
        raise ValueError("Changed upstream model source")
    if hashlib.sha256(WEIGHTS.read_bytes()).hexdigest() != "d8f92934ac8faa8bb3600bb7d60a98edcada25356d5ccdf033b935a67432108a":
        raise ValueError("Changed CSV weights")
    keys = [tuple(row) for row in json.loads(FEATURES.read_text())]
    feature_values, full = truth_table(AAG, 15)
    assert len(keys) == len(feature_values)
    with WEIGHTS.open(newline="") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == ["feature", "value", *CLASSES]
        rows = list(reader)
    decimals = {(r["feature"], r["value"]): tuple(Decimal(r[c]) for c in CLASSES) for r in rows}
    scale = 10 ** max(-x.as_tuple().exponent for vals in decimals.values() for x in vals)
    ints = {k: tuple(int(x * scale) for x in v) for k, v in decimals.items()}
    fmap = {k: v for k, v in zip(keys, feature_values)}
    assert len(fmap) == len(keys)
    oracle8 = ORACLES[8].read_text().splitlines()
    oracle16 = ORACLES[16].read_text().splitlines()
    assert len(oracle8) == 128 and len(oracle16) == 32768
    # The 8-token model is the prefix of a 16-token run whose suffix bits are 0,
    # i.e. eight '(' tokens. The frozen source is causal, so this is a valid
    # cross-length cross-check, in addition to the direct length-8 oracle.
    prefix_extension_mismatches = sum(oracle8[x] != oracle16[x][:7] for x in range(128))
    if prefix_extension_mismatches:
        raise ValueError(f"original model violates prefix causality for left-bracket extension: {prefix_extension_mismatches}")
    learned_names = sorted({k[0] for k in keys})
    assert len(learned_names) == 36
    names = learned_names + ["tokens", "positions", "ones"]
    by_name_pos = {(name, pos): [k for k in keys if k[0] == name and k[1] == pos]
                   for name in learned_names for pos in range(16)}
    for group in by_name_pos.values():
        masks = [fmap[k] for k in group]
        assert len(masks) > 0 and (sum(m.bit_count() for m in masks) == full.bit_count())
        union = 0
        for mask in masks:
            assert union & mask == 0
            union |= mask
        assert union == full
    # Each input assignment x encodes the 15 binary tokens after the fixed BOS.
    domains = {name:{v for key,_,v in keys if key==name} for name in learned_names}
    domains.update(tokens={"(", ")"},positions=set(map(str,range(16))),ones={"_"})
    all_bound = max(sum(max(abs(ints[name,v][c]) for v in values)
                        for name,values in domains.items()) for c in range(3))
    bits = 1 + all_bound.bit_length()
    # Each term is rounded once and then passes through at most 38 additions.
    # Include an extra conservative conversion allowance.
    u = Decimal(2) ** -53
    gamma = (39*u)/(1-39*u)
    max_abs_decimal_sum = Decimal(all_bound)/scale
    round_bound = (gamma+39*u)*max_abs_decimal_sum
    results = {}
    for length in (8, 16):
        sample_count = 1 << (length - 1)
        oracle = ORACLES[length].read_text().splitlines()
        if len(oracle) != sample_count or any(len(row) != length - 1 or set(row) - set(CLASSES) for row in oracle):
            raise ValueError(f"bad original-model oracle for length {length}")
        points = range(sample_count)
        extrema = [[None, None] for _ in CLASSES]
        winner_gap = None
        pair_gap = None
        float_mismatch = 0
        oracle_mismatch = 0
        max_float_error = Decimal(0)
        label_counts = [0, 0, 0]
        # Exact arithmetic from frozen decimal strings and binary64 arithmetic
        # using correctly rounded conversions, separately from the oracle check.
        for x in points:
            integer_labels = []
            for pos in range(1, length):
                score = [0, 0, 0]
                fs = [0.0, 0.0, 0.0]
                exact_fs = [Decimal(0), Decimal(0), Decimal(0)]
                # check_features.py uses "()"[input_bit]; bit 0 is "(", bit 1 is ")".
                token = ")" if (x >> (pos - 1)) & 1 else "("
                for name in names:
                    value = None
                    if name == "tokens": value = token
                    elif name == "positions": value = str(pos)
                    elif name == "ones": value = "_"
                    else:
                        for k in by_name_pos[(name, pos)]:
                            if (fmap[k] >> x) & 1:
                                value = k[2]
                                break
                    if value is not None:
                        key = (name, value)
                        iv, dv = ints[key], decimals[key]
                        for c in range(3):
                            score[c] += iv[c]
                            exact_fs[c] += dv[c]
                            fs[c] += float(dv[c])
                for c, val in enumerate(score):
                    if extrema[c][0] is None or val < extrema[c][0]: extrema[c][0] = val
                    if extrema[c][1] is None or val > extrema[c][1]: extrema[c][1] = val
                order = sorted(range(3), key=lambda c: (-score[c], c))
                integer_labels.append(CLASSES[order[0]])
                label_counts[order[0]] += 1
                gap = score[order[0]] - score[order[1]]
                winner_gap = gap if winner_gap is None else min(winner_gap, gap)
                for a in range(3):
                    for b in range(a + 1, 3):
                        g = abs(score[a] - score[b])
                        pair_gap = g if pair_gap is None else min(pair_gap, g)
                f_order = max(range(3), key=lambda c: fs[c])
                if f_order != order[0]: float_mismatch += 1
                for c in range(3):
                    err = abs(Decimal.from_float(fs[c]) - exact_fs[c])
                    if err > max_float_error: max_float_error = err
            oracle_mismatch += sum(a != b for a, b in zip(integer_labels, oracle[x]))
        if oracle_mismatch:
            raise ValueError(f"integer readout differs from untouched original oracle: n={length}, mismatches={oracle_mismatch}")
        results[str(length)] = {
            "inputs": sample_count,
            "positions_scored": length - 1,
            "examples_scored": sample_count * (length - 1),
            "integer_scale": scale,
            "integer_score_ranges": {c: [str(extrema[i][0]), str(extrema[i][1])] for i,c in enumerate(CLASSES)},
            "score_ranges_exact_decimal": {c: [str(Decimal(extrema[i][0]) / scale), str(Decimal(extrema[i][1]) / scale)] for i,c in enumerate(CLASSES)},
            "minimum_top_vs_runner_up_gap_scaled": str(winner_gap),
            "minimum_top_vs_runner_up_gap_exact_decimal": str(Decimal(winner_gap) / scale),
            "minimum_pairwise_gap_scaled": str(pair_gap),
            "minimum_pairwise_gap_exact_decimal": str(Decimal(pair_gap) / scale),
            "label_counts": dict(zip(CLASSES, label_counts)),
            "signed_bits_for_unbounded_sum_range": bits,
            "unbounded_magnitude_proof": {"absolute_sum_upper_bound_scaled": str(all_bound), "signed_range": [str(-all_bound), str(all_bound)]},
            "float_vs_integer_label_mismatches": float_mismatch,
            "integer_vs_untouched_original_oracle_label_mismatches": oracle_mismatch,
            "float_error_bound_condition": "bound assumes every decimal CSV value is converted to correctly rounded binary64 before 0/1 selection and summation; pandas read_csv default parsing is not assumed to guarantee this",
            "observed_max_float64_score_error": str(max_float_error),
            "conservative_float64_score_error_bound": str(round_bound),
            "minimum_gap_exceeds_twice_float_error_bound": Decimal(winner_gap) > 2 * round_bound,
        }
    OUT.parent.mkdir(exist_ok=True)
    payload = {
        "method": "exhaustive evaluation of results/internal/all_raw.aag features and exact scaled CSV weights",
        "classes": list(CLASSES), "feature_count": len(names), "aag_feature_outputs": len(keys),
        "learned_feature_position_outputs_are_one_hot": True,
        "n8_oracle_matches_n16_prefix_with_eight_left_bracket_suffix": prefix_extension_mismatches == 0,
        "files_sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in (MODEL_SOURCE, WEIGHTS, FEATURES, AAG, FEATURE_CHECKER, FEATURE_CERTIFICATE, ORACLE_GENERATOR, *ORACLES.values())},
        "feature_aag_independent_certificate": json.loads(FEATURE_CERTIFICATE.read_text())["all_raw.aag"],
        "results": results,
        "semantic_boundary": "Proves labels from the categorical raw-feature circuit and frozen CSV readout. It does not prove equality of real-valued or float64 scores, and does not include floating-point score equality as a circuit output.",
    }
    OUT.write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
