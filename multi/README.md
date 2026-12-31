# Exact multi-output local resynthesis

This experiment examines the two strongest AIGs named in the task. `multi.py` forms local windows with exactly three cut leaves and two or three distinct output functions. It computes each root truth table over the shared cut, then searches for a joint AIG DAG.

The local search is a breadth-first enumeration of sets of available three-input truth functions modulo free complemented edges. A transition adds every distinct function realizable as an AND of two available literals. Therefore, when a target bundle is first reached at depth *d*, the search has exhausted all states at depths below *d*. Searches that do not find a realization are reported only as complete through the configured four-node bound. No solver timeout or state-cap cutoff occurred in this run. The construction witness is then substituted into the entire AIG. Each substitution is retained only if a full reachable-DAG rebuild reduces the global AND count. This global test matters because original cut-cone nodes may still serve other logic.

## Results

| Input | 3-leaf candidate bundles checked | Local exact improvement windows | Individually tested globally | Kept | ANDs before → after |
|---|---:|---:|---:|---:|---:|
| Dyck-8 `round0_compress.aag` | 2 | 1 | 1 | 0 | 19 → 19 |
| Dyck-16 `round15_compress.aag` | 131 | 29 | 29 | 0 | 1,068 → 1,068 |

For Dyck-16, 43 checked bundles had no realization within four AND nodes. The remaining checked bundles had exact minima of three or four gates. Some local minima used fewer gates than the union of their old cones, yet replacing a window globally cost one additional gate or left the total unchanged. There was no whole-DAG gain, so the output remains at the existing best gate count. This is a negative result for these selected inputs and this three-leaf, four-gate bound, not evidence that all local multi-output synthesis is ineffective.

The output files are rebuilt AAGs and exhaustively equivalent to their source across all 128 and 32,768 input assignments respectively. `verify.py` reports no mismatching outputs. The JSON records contain the tested roots, exact-search state counts, local bounds, global trial gate counts, and hashes. There was no semantic counterexample. Rejected global trials are recorded in `dyck8.json` and `dyck16.json`.

## Reproduction

From the squish directory:

```sh
uv run --no-project python multi/multi.py results/dyck8/round0_compress.aag multi/dyck8.aag multi/dyck8.json --max-gates 4
uv run --no-project python multi/multi.py results/dyck16/round15_compress.aag multi/dyck16.aag multi/dyck16.json --max-gates 4
uv run --no-project python multi/verify.py results/dyck8/round0_compress.aag multi/dyck8.aag
uv run --no-project python multi/verify.py results/dyck16/round15_compress.aag multi/dyck16.aag
```

The local enumeration currently fixes the cut at three leaves and bounds exact joint DAG size at four AND nodes. It does not search larger windows, more than three outputs, don't-cares, or bounds beyond four. Full-domain verification proves equivalence to the supplied AAGs. The project certificate remains the independent check against the frozen model oracle.
