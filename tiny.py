"""A tiny, fully discrete Transformer-shaped Boolean model.

The input alphabet is one bit per token.  The hidden state has two binary
channels per token, initialized as (token, alternating position embedding).
Each block has binary dot-product attention with hard argmax and a stable
leftmost tie break, a two-channel discrete normalization, residual updates,
and a nonlinear two-layer FFN.  This intentionally small model is an exact
benchmark function, not a trained language model.

All operations below are Boolean and therefore have no hidden rounding or
overflow behavior.  `compile_model` mirrors `oracle` operation-for-operation.
"""

from __future__ import annotations

from typing import Any, Sequence


def _norm(a: int, b: int) -> tuple[int, int]:
    """Binary channel normalization: contrast plus activity indicator."""
    return a ^ b, a | b


def _ffn(a: int, b: int) -> tuple[int, int]:
    """A width-two ReLU-like Boolean MLP with a residual output projection."""
    # Hidden units are the two mutually exclusive directed activations.
    h0 = a & (b ^ 1)
    h1 = b & (a ^ 1)
    # Output projection and residual, with fixed binary weights.
    return a ^ h1, b ^ h0 ^ h1


def _attention(h: Sequence[tuple[int, int]], layer: int) -> list[int]:
    n = len(h)
    out: list[int] = []
    for i in range(n):
        q = h[i][0] ^ (layer & 1)
        # Binary dot product in one dimension: score 1 for a match, 0 otherwise.
        # Stable leftmost argmax is implemented by selecting the first match.
        chosen = h[0][0] ^ h[0][1]
        found = False
        for j in range(n):
            score = 1 ^ (q ^ h[j][1])
            if score and not found:
                chosen = h[j][0] ^ h[j][1]
                found = True
        out.append(chosen)
    return out


def _block(h: Sequence[tuple[int, int]], layer: int) -> list[tuple[int, int]]:
    att = _attention(h, layer)
    result: list[tuple[int, int]] = []
    for (a, b), v in zip(h, att):
        # Attention residual, normalization, then FFN residual.
        na, nb = _norm(a ^ v, b ^ v)
        result.append(_ffn(na, nb))
    return result


def oracle(bits: Sequence[int], layers: int = 2) -> list[int]:
    """Evaluate the exact tiny model and return one Boolean per input token."""
    if len(bits) not in (8, 16, 32):
        raise ValueError("bits must contain exactly 8, 16, or 32 tokens")
    if layers < 0:
        raise ValueError("layers must be non-negative")
    if any(bit not in (0, 1) for bit in bits):
        raise ValueError("tokens must be Boolean integers (0 or 1)")
    h: list[tuple[int, int]] = [(int(x), i & 1) for i, x in enumerate(bits)]
    for layer in range(layers):
        h = _block(h, layer)
    return [a for a, _ in h]


class _Ops:
    """Transparent facade preserving raw versus structurally hashed runs."""

    def __init__(self, g: Any):
        self.g = g

    def and_(self, a: int, b: int) -> int:
        return self.g.and_(a, b)

    def or_(self, a: int, b: int) -> int:
        return self.g.or_(a, b)

    def xor(self, a: int, b: int) -> int:
        return self.g.xor(a, b)

    def mux(self, s: int, t: int, f: int) -> int:
        return self.g.mux(s, t, f)


def compile_model(g: Any, bits: Sequence[int], layers: int = 2) -> list[int]:
    """Compile the model to literals using g.and_/or_/xor_/mux.

    `bits` is a sequence of input literals.  Complemented literals are encoded
    by XOR with 1, and constants are literal integers 0 and 1.
    """
    if len(bits) not in (8, 16, 32):
        raise ValueError("bits must contain exactly 8, 16, or 32 literals")
    if layers < 0:
        raise ValueError("layers must be non-negative")
    o = _Ops(g)
    h: list[tuple[int, int]] = [(x, i & 1) for i, x in enumerate(bits)]

    def norm(a: int, b: int) -> tuple[int, int]:
        return o.xor(a, b), o.or_(a, b)

    def ffn(a: int, b: int) -> tuple[int, int]:
        h0 = o.and_(a, b ^ 1)
        h1 = o.and_(b, a ^ 1)
        return o.xor(a, h1), o.xor(o.xor(b, h0), h1)

    for layer in range(layers):
        att: list[int] = []
        n = len(h)
        for i in range(n):
            q = o.xor(h[i][0], layer & 1)
            chosen = o.xor(h[0][0], h[0][1])
            found = 0
            for j in range(n):
                score = o.xor(1, o.xor(q, h[j][1]))
                take = o.and_(score, found ^ 1)
                value = o.xor(h[j][0], h[j][1])
                chosen = o.mux(take, value, chosen)
                found = o.or_(found, score)
            att.append(chosen)
        next_h: list[tuple[int, int]] = []
        for (a, b), v in zip(h, att):
            na, nb = norm(o.xor(a, v), o.xor(b, v))
            next_h.append(ffn(na, nb))
        h = next_h
    return [a for a, _ in h]

