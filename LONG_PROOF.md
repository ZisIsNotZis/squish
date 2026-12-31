# Dynamic key attention primitive proof

`long_proof.py` independently checks the AIG state-update primitive used by
the periodic long-context Dyck extension. It imports `step(g, count, age,
hit)` from `long_scale.py`; the function appends gates to `g` and returns
`(new_count, new_age, take_self)`, with each word represented as a list of
little-endian AIG literals. The primitive has `2w+1` inputs and outputs: the
`w` bits of count, the `w` bits of age, and one hit bit.

Run from the repository root with:

```sh
uv run --with z3-solver python long_proof.py
```

The default invocation checks widths 3 through 14 and writes
`results/long/proof.json`. `--min-width`, `--max-width`, `--timeout-ms`, and
`--output` select a narrower run, solver timeout, or report path. Each width
uses stream length `n=2^w`, hence the field width is exactly
`ceil(log2(n))`.

## State and reference transition

Immediately before consuming position `i`, `c` counts earlier matches for
this query predicate. `d` is `i-last_index` for the latest earlier match,
with the empty-history initialization `c=0,d=i`. `hit` says the current key
matches. The reference update is:

```text
c' = c + hit
d' = 1                 if hit
     d + 1 (mod 2^w)   otherwise
take_self = hit and (c == 0 or c + 1 < d)
```

The comparison is mathematical unsigned comparison. The checker extends both
operands to `w+1` bits before forming `c+1`, so the reference expression
cannot wrap. The returned state words use `w`-bit modular arithmetic. The
last transition may wrap a state word, but no later scan position consumes
that state.

For each width, the SAT query assumes exactly this state invariant:

```text
0 <= i <= 2^w - 1
c <= i
c == 0  => d == i
c > 0   => 1 <= d <= i - c + 1
```

The upper bound on `i` covers every position in a length-`2^w` stream,
including the final position where the stored count can already be
`2^w-1`. The empty history is checked at `i=0` and after arbitrary runs with
no hit. A hit with `c=0` must select self; when `c+1 == d`, the strict
inequality is false and the previous value wins. At the maximum count, the
mathematical comparison must also stay false for the reachable `d=1` state.
The implementation guards the overflow bit so the wrapped count does not
incorrectly make this look like `0 < 1`.

## Proof method and limits

For every width, the script constructs the implementation AIG and translates
each AND gate and complemented literal to Z3 Boolean expressions. It then
asks Z3 whether any valid state and hit input makes any returned bit differ
from the separate reference equations. `unsat` proves all returned bits agree
for all inputs satisfying the invariant. The report records the solver result,
primitive gate count, elapsed solver time, tie rule, and width.

This proves the count/age transition and self-selection decision only. It
does not prove the surrounding AIG's last-value register wiring, the periodic
extension's full output function, or equivalence to a larger Transformer.
Those require separate end-to-end checks.
