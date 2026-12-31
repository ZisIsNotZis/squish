"""Exact bit-heap readout for extended Dyck categorical score rows.

The input is a list of 39 one-hot rows.  Each item is ``(literal,
(F, P, T))`` with integer, commonly scaled weights.  Construction is
linear in the number of set coefficient bits; it never enumerates inputs.
"""
from aig import Graph


def _full_add(g, a, b, c):
    """Return sum and carry literals for three one-bit operands."""
    t = g.xor(a, b)
    return g.xor(t, c), g.mux(t, c, a)


def _sum_coefficients(g, rows, left, right, width):
    """Build an exact signed sum of (literal, coefficient) terms."""
    # Fold x and !x into a constant plus a single signed coefficient of x.
    constant = 0
    coeff = {}
    for row in rows:
        for lit, scores in row:
            value = scores[left] - scores[right]
            if lit & 1:
                constant += value
                value = -value
            if value:
                base = lit & ~1
                if base:
                    coeff[base] = coeff.get(base, 0) + value
    coeff = {lit: value for lit, value in coeff.items() if value}
    # Signed representation with enough headroom for every possible input.
    mask = (1 << width) - 1
    columns = [[] for _ in range(width + 1)]
    encoded_constant = constant & mask
    for bit in range(width):
        if encoded_constant >> bit & 1:
            columns[bit].append(1)
    for lit, value in coeff.items():
        encoded = value & mask
        for bit in range(width):
            if encoded >> bit & 1:
                columns[bit].append(lit)

    # Column-wise carry-save compression.  A full adder reduces three bits
    # in one column to one bit there and one carry in the next column.
    for bit in range(width):
        column = columns[bit]
        while len(column) > 2:
            a, b, c = column.pop(), column.pop(), column.pop()
            s, carry = _full_add(g, a, b, c)
            column.append(s)
            if bit + 1 < width:
                columns[bit + 1].append(carry)
    # The remaining two rows are added with a ripple adder.  Keeping the
    # final representation modulo 2**width is exact by the proven bound.
    xrow = [col[0] if col else 0 for col in columns[:width]]
    yrow = [col[1] if len(col) > 1 else 0 for col in columns[:width]]
    carry = 0
    result = []
    for x, y in zip(xrow, yrow):
        t = g.xor(x, y)
        result.append(g.xor(t, carry))
        carry = g.mux(t, carry, x)
    return result


def build(g, rows):
    """Return ``[P_lit, T_lit]`` for 39 one-hot ``(F,P,T)`` score rows.

    The two independent differences are F-P and P-T. F-T is their exact
    sum, so only two arithmetic heaps are needed. The sign bits determine
    the same strict comparisons as the original integer scores.
    """
    if len(rows) != 39:
        raise ValueError(f"expected 39 rows, got {len(rows)}")
    if any(not row for row in rows):
        raise ValueError("empty one-hot row")
    # Share a signed width that covers all three differences, including F-T.
    bound = max(sum(max(abs(s[a] - s[b]) for _, s in row)
                    for row in rows)
                for a, b in ((0, 1), (1, 2), (0, 2)))
    width = max(2, bound.bit_length() + 1)
    fp = _sum_coefficients(g, rows, 0, 1, width)
    pt = _sum_coefficients(g, rows, 1, 2, width)
    ft = []
    carry = 0
    for a, b in zip(fp, pt):
        t = g.xor(a, b)
        ft.append(g.xor(t, carry))
        carry = g.mux(t, carry, a)
    # Sign bits mark negative differences. P wins when F-P < 0 and P-T >= 0;
    # T wins when F-T < 0 and P-T < 0. The no-tie proof excludes equality.
    p_lit = g.and_(fp[-1], pt[-1] ^ 1)
    t_lit = g.and_(ft[-1], pt[-1])
    return [p_lit, t_lit]
