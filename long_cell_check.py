"""Independent structural and arithmetic checker for long_scale readout cells.

The checker accepts the signature, pinned integer weights, and a swept packed
AIG cell.  It rebuilds the score arithmetic with a separate implementation,
then compares canonical structural fingerprints of both output cones.  The
proof is algebraic over one-hot feature rows; no sequence enumeration is used.
"""
from __future__ import annotations



class _Builder:
    """Small local AIG builder, deliberately independent of :mod:`aig`."""

    def __init__(self, n: int):
        self.n = n
        self.gates: list[tuple[int, int]] = []
        self.memo: dict[tuple[int, int], int] = {}

    def land(self, x: int, y: int) -> int:
        if x < y:
            x, y = y, x
        if y == 0 or x == (y ^ 1):
            return 0
        if y == 1 or x == y:
            return x
        key = (x, y)
        if key not in self.memo:
            self.gates.append(key)
            self.memo[key] = 2 * (self.n + len(self.gates))
        return self.memo[key]

    def lor(self, x: int, y: int) -> int:
        return self.land(x ^ 1, y ^ 1) ^ 1

    def xor(self, x: int, y: int) -> int:
        return self.mux(x, y ^ 1, y)

    def mux(self, s: int, t: int, f: int) -> int:
        return self.lor(self.land(s, t), self.land(s ^ 1, f))


def _fa(g: _Builder, a: int, b: int, c: int) -> tuple[int, int]:
    p = g.xor(a, b)
    return g.xor(p, c), g.mux(p, c, a)


def _word_add(g: _Builder, x: list[int], y: list[int]) -> list[int]:
    carry, out = 0, []
    for a, b in zip(x, y):
        prop = g.xor(a, b)
        out.append(g.xor(prop, carry))
        carry = g.mux(prop, carry, a)
    return out


def _balanced_sum(g: _Builder, words: list[list[int]], width: int) -> list[int]:
    layer = list(words) or [[0] * width]
    while len(layer) > 1:
        layer = [_word_add(g, a, b) for a, b in zip(layer[::2], layer[1::2])] + (layer[-1:] if len(layer) % 2 else [])
    return layer[0]


def _baseline(row, weights, name: str, left: int, right: int, width: int) -> int:
    values = [weights[name, key][left] - weights[name, key][right] for key, _ in row]
    mask = (1 << width) - 1
    choices = sorted(set(values))
    def rank(base):
        deltas = {v - base for v in values}
        return (sum((d & mask).bit_count() for d in deltas), len(deltas), abs(base), base)
    return min(choices, key=rank)


def _sparse_difference(g: _Builder, rows, weights, left: int, right: int, width: int) -> list[int]:
    """Independently reproduce the sparse one-hot conditional sum."""
    mask = (1 << width) - 1
    constant, words = 0, []
    for name, row in rows:
        base = _baseline(row, weights, name, left, right, width)
        constant += base
        groups: dict[int, list[int]] = {}
        for key, lit in row:
            delta = weights[name, key][left] - weights[name, key][right] - base
            if delta:
                groups.setdefault(delta, []).append(lit)
        word = [0] * width
        for delta, literals in groups.items():
            active = literals[0]
            for lit in literals[1:]:
                active = g.lor(active, lit)
            encoded = delta & mask
            for bit in range(width):
                if (encoded >> bit) & 1:
                    word[bit] = g.lor(word[bit], active)
        if any(word):
            words.append(word)
    constant_word = [(constant >> bit) & 1 for bit in range(width)]
    return _balanced_sum(g, [constant_word, *words], width)


def _canonical(gates, outputs, size, intern):
    """Return complemented-edge canonical IDs for an AIG's outputs."""
    if size < 0:
        raise ValueError("size must be nonnegative")
    values = [None] * (size + len(gates) + 1)
    values[0] = 0
    for i in range(1, size + 1):
        values[i] = i

    def key(lit):
        if not isinstance(lit, int) or lit < 0 or lit // 2 >= len(values):
            raise ValueError(f"invalid literal {lit!r}")
        expr = values[lit // 2]
        if expr is None:
            raise ValueError("gate references a future or missing node")
        return expr, lit & 1

    for j, pair in enumerate(gates):
        if not isinstance(pair, (tuple, list)) or len(pair) != 2:
            raise ValueError(f"malformed gate {j}")
        a, b = pair
        if any(not isinstance(v, int) or v < 0 or v // 2 >= size + j + 1 for v in pair):
            raise ValueError(f"non-topological or invalid gate {j}: {pair!r}")
        ka, kb = key(a), key(b)
        if ka > kb:
            ka, kb = kb, ka
        # One shared dictionary across reference and candidate. Equality
        # compares complete child pairs even under a dictionary collision.
        values[size+j+1] = intern.setdefault((ka,kb), size+1+len(intern))

    def output_key(lit):
        return key(lit)

    return tuple(output_key(x) for x in outputs)


def verify(sig, weights, size, gates, outs):
    """Check a swept cell against an independent exact score derivation.

    Args:
        sig: ``long_scale.signature`` rows: ``(name, ((key, literal), ...))``.
        weights: mapping ``(feature_name, category_string) -> (F, P, T)``;
            values must be the exact integers returned by ``dyck.load``.
        size: number of template input ports.
        gates: topological sequence of packed AIG AND input-literal pairs.
        outs: two output literals, encoded as P and T indicators.

    Returns a short proof summary. Raises ``ValueError`` on any mismatch.
    The supplied feature rows must denote one-hot categorical features, as
    established by the caller's front-end proof.
    """
    if len(sig) != 39:
        raise ValueError(f"expected 39 categorical rows, got {len(sig)}")
    if len(outs) != 2:
        raise ValueError("expected [P, T] outputs")
    names = set()
    parsed, bounds = [], []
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
            try:
                score = weights[name, key]
            except KeyError as exc:
                raise ValueError(f"missing pinned weight {name}:{key}") from exc
            if len(score) != 3 or any(not isinstance(v, int) for v in score):
                raise ValueError(f"weights must be three exact integers for {name}:{key}")
            row.append((key, lit))
        if not row:
            raise ValueError(f"empty categorical row {name}")
        parsed.append((name, row))

    for a, b in ((0, 1), (1, 2), (0, 2)):
        bounds.append(sum(max(abs(weights[name, key][a] - weights[name, key][b])
                              for key, _lit in row)
                          for name, row in parsed))
    width = max(2, max(bounds).bit_length() + 1)
    if max(bounds) >= (1 << (width - 1)):
        raise AssertionError("signed-width derivation failed")

    ref = _Builder(size)
    # sparse_readout's selected pair order is F-P and P-T.  The third
    # difference is their modulo-width sum, matching the tie priority.
    fp = _sparse_difference(ref, parsed, weights, 0, 1, width)
    pt = _sparse_difference(ref, parsed, weights, 1, 2, width)
    ft, carry = [], 0
    for a, b in zip(fp, pt):
        prop = ref.xor(a, b)
        ft.append(ref.xor(prop, carry))
        carry = ref.mux(prop, carry, a)
    expected = [ref.land(fp[-1], pt[-1] ^ 1), ref.land(ft[-1], pt[-1])]

    intern = {}
    actual_fp = _canonical(gates, outs, size, intern)
    reference_fp = _canonical(ref.gates, expected, size, intern)
    if actual_fp != reference_fp:
        raise ValueError("cell gate structure does not match independently derived score circuit")
    return {"valid": True, "rows": 39, "ports": size, "gates": len(gates),
            "width": width, "pair_bounds": tuple(bounds),
            "tie_rule": "F wins ties over P; P wins ties over T"}
