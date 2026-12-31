# 16-token residual compression experiments

These experiments try two non-BDD representations of the exact difference
between the model outputs and the ideal prefix-state machine. They use the
frozen 15-input, 30-output truth tables only to derive a candidate. Acceptance
is checked against `models/dyck/oracle16.txt`, which is read directly and
enumerated over all 32,768 assignments.

## Results

| Representation | Before ABC ANDs / depth | After ABC + SAT ANDs / depth | Full oracle mismatches |
|---|---:|---:|---:|
| Shared prime-implicant cover, output bits independently covered | 5,400 / 595 | 2,722 / 28 | 0 |
| Exact residual-vector classes covered by cubes | 6,011 / 665 | 2,805 / 29 | 0 |
| Existing best circuit | — | 1,068 / 28 | 0 |

The first representation is the better of the two new candidates, but remains
1,654 ANDs above the existing best. The second representation found 67
nonzero output-vector classes and explicitly decoded them. Reifying those
classes did not expose useful sharing. This is evidence against these two
forms of sparse cube cover for this residual. It does not show that all
non-BDD methods are ineffective.

The residual is concentrated in nine of the thirty output bits. Their
individual on-set sizes are `32, 32, 256, 232, 192, 428, 566, 428, 896`.
Although the on-sets are small, their prime covers still produce 1,024
selected shared cubes and 14,077 fixed literals. Sparse minterm count alone
therefore did not predict a small circuit.

An early greedy implementation removed covered points from every output even
when the selected cube was not an implicant of that output. It failed with
567 mismatches, first at assignment 376. The implementation now only credits a
cube to outputs for which the full cube is contained in the on-set. The
accepted candidates have zero mismatches on the original oracle.

## Reproduction

From the project root, run:

```sh
uv run --python 3.13 --with z3-solver==4.15.4.0 python residual/run.py
```

The script rebuilds both pre-ABC AAGs, runs the ABC local plus SAT-enabled
sequence with ABC's equivalence check, exhaustively compares every candidate
with the untouched oracle, and writes `certification.json`. Per-candidate
timings, hashes, gate counts, depths, and ABC logs are kept beside this file.
The measured ABC-plus-equivalence times were 2.11 seconds and 2.49 seconds.
Reported peak child RSS was 34,044 KiB. `sparse_cover.json` and
`pattern_partition.json` record candidate-generation details.

All results are upper bounds in the two-input AND metric. No global minimality
claim is made.
