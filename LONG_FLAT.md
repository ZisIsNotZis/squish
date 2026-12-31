# Full spatial flattening of periodic Dyck AIGs

`long_flat.cpp` expands each position-specific readout template into one AIG,
then applies a single global structural hash across the shared front and every
position. It preserves each input and both output literals for every position.
The output is binary AIGER at `_private/spatial/flat/{N}.aig`; the source must be the
`{N}-best.net` packed network produced by `long_scale.py`.

## Transform

Literals are 32-bit AIGER literals: `0` is false, `1` is true, and complement
flips bit 0. For every AND, the exporter first applies only these identities:
`0 & x = 0`, `1 & x = x`, `x & x = x`, and `x & !x = 0`. It sorts fanins,
then probes a direct-mapped table with 2^23 slots. Its exact key is
`(max_literal << 32) | min_literal`, and its slot is
`splitmix64(key) & (2^23 - 1)`. The full 64-bit key is compared before reuse.
A collision replaces the stored key, so it can only miss later sharing; it
cannot merge different pairs. Once all outputs are collected, a backward
reachability pass removes gates outside every output cone, and a forward pass
compacts the remaining topological AIG.

This is a structural pass, not a claim of minimum circuit size. It does not
perform distributive, functional, or cross-output algebraic rewriting. The
`hash_hits` count records exact pair reuse. `raw_to_global_saved` also includes
constant and identity simplifications. `global_to_sweep_removed` counts gates
that became dead after flattening.

## Results

The counts below include the entire flattened network, with the original
`N-1` input bits and `2(N-1)` output literals preserved. Depth is the maximum
AND depth at any retained output. Byte counts are binary AIGER file sizes.

| Tokens | Raw expanded ANDs | After global pass | Live ANDs | Hash hits | Saved by global pass | Dead gates removed | Depth | AIGER bytes |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 8 | 44,699 | 44,574 | 44,323 | 125 | 125 | 251 | 133 | 114,939 |
| 16 | 122,444 | 121,973 | 121,280 | 471 | 471 | 693 | 156 | 317,770 |
| 32 | 271,668 | 270,767 | 269,237 | 857 | 901 | 1,530 | 207 | 708,590 |
| 64 | 567,777 | 566,046 | 562,917 | 1,613 | 1,731 | 3,129 | 305 | 1,489,604 |
| 128 | 1,162,348 | 1,158,969 | 1,152,645 | 3,114 | 3,379 | 6,324 | 499 | 3,067,683 |
| 256 | 2,358,728 | 2,352,236 | 2,339,493 | 5,923 | 6,492 | 12,743 | 885 | 6,344,225 |
| 512 | 5,084,566 | 5,068,526 | 5,036,196 | 15,264 | 16,040 | 32,330 | 1,655 | 13,781,510 |
| 1,024 | 10,338,646 | 10,315,190 | 10,248,781 | 22,755 | 23,456 | 66,409 | 3,193 | 28,173,938 |
| 2,048 | 20,946,460 | 20,906,432 | 20,770,888 | 39,317 | 40,028 | 135,544 | 6,267 | 57,382,938 |
| 4,096 | 42,367,136 | 42,290,493 | 42,014,634 | 76,299 | 76,643 | 275,859 | 12,413 | 116,554,858 |
| 8,192 | 85,626,365 | 85,459,311 | 84,898,856 | 166,900 | 167,054 | 560,455 | 24,703 | 236,434,635 |
| 16,384 | 172,926,670 | 172,595,457 | 171,457,402 | 331,207 | 331,213 | 1,138,055 | 49,281 | 481,181,123 |

At 16,384 tokens, global structural hashing and trivial identities remove
331,213 of 172,926,670 expanded gates (0.192%). The dead-cone sweep removes a
further 1,138,055 gates (0.658% of the expanded count). The direct-mapped table
records 164,206,849 occupied-slot replacements at this scale; those conflicts
are missed reuse opportunities, not unsound merges. The 12 AIGER files total
945,551,813 bytes.

## Verification and reproduction

For every size, `long_flat.py` evaluates the emitted AIG on the 64 packed input
lanes stored in the source `.net` file and compares every output against the
corresponding `{N}.bits` fixture. All checks reported zero mismatches. The
machine-readable hashes, interface counts, gate counts, depths, hash counters,
and per-size timings are in [`results/long/flat.json`](results/long/flat.json).
The independent replay is tracked separately from this packed-fixture check.

Run the full series from the repository root with:

```sh
uv run python long_flat.py
```

To run selected sizes, pass token lengths as arguments. `SQUISH_SCALE_DIR` and
`SQUISH_FLAT_DIR` override the default source and output directories. The
script recompiles the exporter, writes each standalone AIGER file, runs the
64-lane fixture check, and updates `results/long/flat.json` by token length.
