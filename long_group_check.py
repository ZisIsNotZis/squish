"""Independent verifier for categorical grouped long-readout circuits.

Unlike the sparse baseline checker, this checker enumerates each proposed
feature group and reconstructs its exact one-hot minterms.  It uses only the
pinned integer scores and the supplied signature; no builder implementation
or generated expressions are trusted.
"""
from __future__ import annotations

from itertools import product

from long_cell_check import _Builder, _canonical


def _balanced_add(g: _Builder, words: list[list[int]], width: int) -> list[int]:
    layer = list(words) or [[0] * width]
    while len(layer) > 1:
        layer = [_add(g, a, b) for a, b in zip(layer[::2], layer[1::2])] + (layer[-1:] if len(layer) % 2 else [])
    return layer[0]


def _add(g: _Builder, x: list[int], y: list[int]) -> list[int]:
    carry, out = 0, []
    for a, b in zip(x, y):
        prop = g.xor(a, b)
        out.append(g.xor(prop, carry))
        carry = g.mux(prop, carry, a)
    return out


def _group_difference(g: _Builder, rows, weights, group, left: int, right: int,
                      width: int) -> list[int]:
    """Encode exact grouped sums by enumerated one-hot combination minterms."""
    combinations = list(product(*(rows[index][1] for index in group)))
    minterms = []
    values = []
    mask = (1 << width) - 1
    for combo in combinations:
        minterm = 1
        total = 0
        for row_index, (key, lit) in zip(group, combo):
            minterm = g.land(minterm, lit)
            name = rows[row_index][0]
            score = weights[name, key]
            total += score[left] - score[right]
        minterms.append(minterm)
        values.append(total & mask)
    out = []
    for bit in range(width):
        mask_bits = [(value >> bit) & 1 for value in values]
        invert = sum(mask_bits) * 2 > len(mask_bits)
        active = 0
        for minterm, bit_value in zip(minterms, mask_bits):
            if bit_value != invert:
                active = g.lor(active, minterm)
        out.append(active ^ int(invert))
    return out


def verify(sig, weights, size, gates, outs, groups):
    """Independently verify a grouped categorical readout implementation.

    ``groups`` partitions the original signature row indices.  Every row in
    every group participates in each enumerated combination.  The returned
    proof summary includes the derived width and group product sizes.
    """
    if len(outs) != 2:
        raise ValueError("expected [P, T] outputs")
    parsed = []
    names = set()
    for name, items in sig:
        if name in names:
            raise ValueError(f"duplicate feature row {name}")
        names.add(name)
        row, seen = [], set()
        for key, lit in items:
            if key in seen:
                raise ValueError(f"duplicate category {name}:{key}")
            seen.add(key)
            if not isinstance(lit, int) or lit < 0 or lit // 2 > size:
                raise ValueError(f"category literal outside cell inputs: {name}:{key}={lit}")
            if (name, key) not in weights:
                raise ValueError(f"missing pinned weight {name}:{key}")
            score = weights[name, key]
            if len(score) != 3 or any(not isinstance(v, int) for v in score):
                raise ValueError(f"weights must be three exact integers for {name}:{key}")
            row.append((key, lit))
        if not row:
            raise ValueError(f"empty categorical row {name}")
        parsed.append((name, row))
    if not isinstance(groups, (list, tuple)) or not groups:
        raise ValueError("groups must be a nonempty partition")
    flattened = []
    normalized = []
    for group in groups:
        if not isinstance(group, (list, tuple)) or not group:
            raise ValueError("groups must contain nonempty index lists")
        current = []
        for index in group:
            if not isinstance(index, int) or index < 0 or index >= len(parsed):
                raise ValueError(f"invalid row index in groups: {index!r}")
            current.append(index)
            flattened.append(index)
        normalized.append(current)
    if sorted(flattened) != list(range(len(parsed))):
        raise ValueError("groups do not partition all signature rows exactly once")

    bounds = []
    for left, right in ((0, 1), (1, 2), (0, 2)):
        bounds.append(sum(max(abs(weights[name, key][left] - weights[name, key][right])
                              for key, _lit in row) for name, row in parsed))
    width = max(2, max(bounds).bit_length() + 1)
    ref = _Builder(size)
    diffs = []
    for left, right in ((0, 1), (1, 2)):
        group_words = [_group_difference(ref, parsed, weights, group, left, right, width)
                       for group in normalized]
        diffs.append(_balanced_add(ref, group_words, width))
    ft = _add(ref, diffs[0], diffs[1])
    fp, pt = diffs[0][-1], diffs[1][-1]
    expected = [ref.land(fp, pt ^ 1), ref.land(ft[-1], pt)]

    intern = {}
    actual = _canonical(gates, outs, size, intern)
    reference = _canonical(ref.gates, expected, size, intern)
    if actual != reference:
        raise ValueError("grouped circuit does not match independently enumerated score circuit")
    return {"valid": True, "rows": len(parsed), "groups": len(normalized),
            "group_sizes": tuple(len(group) for group in normalized),
            "combination_counts": tuple(_product_size(parsed, group) for group in normalized),
            "ports": size, "gates": len(gates), "width": width,
            "pair_bounds": tuple(bounds),
            "tie_rule": "F wins ties over P; P wins ties over T"}


def _product_size(rows, group):
    result = 1
    for index in group:
        result *= len(rows[index][1])
    return result
