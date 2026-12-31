# Independent certification of flattened long circuits

`long_flat_check.py` certifies each `_private/spatial/flat/{tokens}.aig` against its packed `_private/spatial/scale/{tokens}-best.net` source. It covers all 12 lengths from 8 through 16,384 tokens.

The C++ checker rebuilds the front and every readout instance from the packed source. It independently applies the documented signed-literal simplifications and direct-mapped structural hash, then marks the full output cone live. It streams the flattened binary AIGER gates in order and requires every gate's two remapped fanins to match the corresponding live source gate exactly. It then compares every output literal in order. Because gates and literals match structurally, all input assignments are covered; no sampling or finite truth table is used.

The Python driver also verifies source and AIG SHA-256 hashes against `results/long/flat.json`, and checks replayed gate counts against that manifest. Each C++ run is limited to one CPU and a 2 GiB address space. Results and per-run peak RSS are recorded in `results/long/flat_check.json`.

Reproduce with:

```sh
uv run --no-project python long_flat_check.py
```

This certificate proves the exported AIGs are exactly the deterministic, pruned structural replay of the packed networks. It does not claim that the flattened networks are globally minimum AND circuits.
