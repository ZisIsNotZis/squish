# ABC synthesis adapter

`synthesis/abc_optimize.py` accepts a combinational ASCII AIGER (`.aag`) circuit, converts it to binary AIGER for the bundled ABC executable, runs a fixed AIG optimization script, exports optimized ASCII AIGER, then runs ABC CEC against the converted original. The output is created before CEC finishes, so a nonzero status means the output is diagnostic only and must not be accepted. Logs go to `<output>.log` unless `--log` is supplied.

```sh
./synthesis/abc_optimize.py circuit.aag circuit.abc.aag
```

The adapter intentionally rejects latches and non-canonical variable numbering. It retains primary input and output symbol lines. AIGER comments are not carried forward. The synthesis script is `strash; rewrite; refactor; balance; rewrite; refactor; balance; resub; rewrite; balance; dch; ifraig`. These are heuristic optimization passes. CEC establishes equivalence, not global minimum size.

## ABC binary

`bin/abc` is the `yosys-abc` executable from Ubuntu package `yosys-abc` version `0.66-1` (amd64), obtained from the configured Ubuntu mirror. At runtime it reports `UC Berkeley, ABC 1.01` (SHA-256 `370c05f3437b26a165e760a5106f2e3882b1666fa9ed3113169b3c5aa5e00276`). It is dynamically linked against the host's readline, bz2, zlib, C++ runtime, and libc. This keeps a working ABC binary in the project without requiring compilation or a system-wide install. Ubuntu package license metadata is available with the distribution package. The original ABC project is at <https://github.com/berkeley-abc/abc>.

## Tests performed

- `simple.aag` (2 inputs, one AND): exported valid `.aag`, CEC reported equivalent.
- `xor.aag` (2 inputs, 3 ANDs, named inputs/output): exported valid `.aag`, retained I/O names, CEC reported equivalent.
- ABC's output gate/depth statistics and CEC output are recorded in each per-circuit log.

## Simplifier and eSLIM assessment

**Simplifier** is a plausible low-cost post-ABC experiment. The 2025 paper describes precomputed small-function circuits and three-input, up-to-three-output subcircuit replacements, and reports roughly 4% additional average AIG size reduction after ABC on its benchmark set. It is explicitly local, with no whole-network optimality guarantee. The public C++ source was built successfully from the repository. A direct `.aag` run failed on its `aag ...` header because the source instantiates `BenchToCircuit` regardless of the requested `AIG` basis. An integration caveat surfaced in code inspection: the executable's input path instantiates `BenchToCircuit` regardless of the requested `AIG` basis, while its README describes an AIG basis. Therefore this checkout does not directly consume `.aag` as its CLI suggests. A reliable integration would require explicit AIG↔BENCH conversion and final CEC, or adapting its parser. No Simplifier gain is claimed here.

**eSLIM** fits the AIGER interface more directly and provides SAT-based local exact synthesis with don't-care-aware relations and optional windowing. The 2024 paper reports improvements over ABC alone on benchmark suites, while also explaining that window partitioning trades completeness for tractability. Its `reduce.py` accepts `.aag` and `.aig`, and supports `--syn-mode sat`, `--aig`, and optional ABC inprocessing. This checkout has uninitialized `aiger` and CaDiCaL submodules, and its Python bindings plus solver configuration are additional build/runtime requirements. It is a follow-on experiment rather than a dependency for the small adapter delivered here. Any result should still pass an independent all-output CEC check.

References:

- Averkov et al., [Simplifier: A New Tool for Boolean Circuit Simplification](https://arxiv.org/abs/2503.19103), 2025. Source: <https://github.com/SPbSAT/simplifier>.
- Reichl, Slivovsky, and Szeider, [eSLIM: Circuit Minimization with SAT Based Local Improvement](https://doi.org/10.4230/LIPIcs.SAT.2024.23), SAT 2024. Source: <https://github.com/fxreichl/eSLIM>.
