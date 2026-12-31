#!/usr/bin/env python3
"""Independent exhaustive witness generator for results/formulas/feedback.json."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FEEDBACK = ROOT / "results/formulas/feedback.json"
EXPECTED_SHA256 = "1c4b70e8b31ed6f5253e70a3dfef13e10c2cbe1e2d0128698ad0391356b229f2"


def candidate(bits):
    """Run feedback2 verbatim as simultaneous Boolean state updates."""
    s = [0, 1] + [0] * 7
    labels = []
    first_threshold_error = None
    height = 0
    valid = True
    for step, x in enumerate(bits, 1):
        old = s
        if step & 1:
            nxt = [
                ((not x) and (old[0] or old[1])) or (x and old[2]),
                x and old[0] and (not old[2]),
                ((not x) and old[0]) or (x and old[3]),
                ((not x) and old[2]) or (x and old[4]),
                ((not x) and old[3]) or (x and old[5]),
                ((not x) and old[4]) or (x and old[6]),
                ((not x) and old[5]) or (x and old[7]),
                ((not x) and old[6]) or (x and old[7]),
                ((not x) and old[7]) or (x and old[8]),
            ]
        else:
            nxt = [
                ((not x) and (old[0] or old[1])) or (x and old[2]),
                x and old[0] and (not old[2]),
                ((not x) and old[0]) or (x and old[3]),
                ((not x) and old[2]) or (x and old[4]),
                ((not x) and old[3]) or (x and old[5]),
                ((not x) and old[4]) or (x and old[6]),
                ((not x) and old[5]) or (x and old[6]),
                ((not x) and old[6]) or (x and old[7]),
                ((not x) and old[7]) or (x and old[8]),
            ]
        s = [int(v) for v in nxt]

        height += 1 - 2 * x
        valid = valid and height >= 0
        ideal = [int(valid and height > 0), int(valid and height == 0)]
        labels.extend(s[:2])
        # s2..s8 are the saturated predicates valid AND height >= 2..8.
        expected_thresholds = [int(valid and height >= j) for j in range(2, 9)]
        actual_thresholds = s[2:]
        if first_threshold_error is None and expected_thresholds != actual_thresholds:
            j = next(j for j, (a, e) in enumerate(zip(actual_thresholds, expected_thresholds), 2) if a != e)
            first_threshold_error = {
                "position": step,
                "threshold": j,
                "expected": expected_thresholds[j - 2],
                "actual": actual_thresholds[j - 2],
            }
    return labels, first_threshold_error


def ideal(bits):
    h, valid, out = 0, True, []
    for x in bits:
        h += 1 - 2 * x
        valid = valid and h >= 0
        out.extend((int(valid and h > 0), int(valid and h == 0)))
    return out


def inspect(n):
    witnesses = []
    for number in range(1 << n):
        bits = [(number >> j) & 1 for j in range(n)]
        got, threshold_error = candidate(bits)
        want = ideal(bits)
        if got == want:
            continue
        k = next(i for i, (a, e) in enumerate(zip(got, want)) if a != e)
        witnesses.append({
            "input_number": number,
            "input_bits_lsb_first": "".join(map(str, bits)),
            "parenthesis_word": "".join(")" if b else "(" for b in bits),
            "first_label_error": {
                "position": k // 2 + 1,
                "channel": "P" if k % 2 == 0 else "T",
                "expected": want[k],
                "actual": got[k],
            },
            "first_internal_threshold_error": threshold_error,
        })
    return witnesses


def main():
    raw = FEEDBACK.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit(f"feedback.json SHA-256 changed: {digest}")
    data = json.loads(raw)
    rule = data["feedback2"]
    if rule["init"] != [0, 1] + [0] * 7:
        raise SystemExit("feedback2 initial state changed")
    result = {
        "method": "independent direct recurrence enumeration; input bits are LSB-first, x=0 means '(' and x=1 means ')'; labels checked after each step",
        "feedback_json_sha256": digest,
        "feedback2_rule": rule,
        "domains": {},
    }
    for n in (7, 15):
        rows = inspect(n)
        result["domains"][str(n)] = {"assignments": 1 << n, "mismatch_count": len(rows), "witnesses": rows}
    (ROOT / "results/formulas/witnesses.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({n: v["mismatch_count"] for n, v in result["domains"].items()}))


if __name__ == "__main__":
    main()
