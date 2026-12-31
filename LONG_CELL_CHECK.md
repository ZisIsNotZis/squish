# Long sparse score cell checker

`long_cell_check.verify(sig, weights, size, gates, outs)` checks one swept
template cell. It accepts a `long_scale.signature` result, the exact integer
mapping returned by `dyck.load()`, the port count, packed AND input pairs, and
the two output literals from `long_scale.cell(..., optimized=False)`.

The checker independently reconstructs the sparse one-hot readout used by the
baseline. For each of F−P and P−T, it selects the row baseline with the
documented bit-work ordering, groups categories by their integer delta, ORs
the one-hot category literals, and forms each delta word. It adds the constant
and partial words with a balanced ripple-adder tree. It derives the shared
signed width from the maximum absolute category difference per row, summed
over all 39 rows. That bound proves signed decoding of the modulo result is
exact for every legal one-hot feature assignment.

It computes F−T as the modulo-width sum of those two words and derives the P
and T indicators using strict/inclusive comparisons. The tie priority is F
over P over T: P wins iff F−P < 0 and P−T >= 0; T wins iff F−T < 0 and P−T <
0. Those conditions include ties and leave F as the fallback.

Finally, it checks both actual output cones against its independently built
reference using shared exact IDs for pairs of child literals, primary inputs, and
complemented edges. Dead swept nodes and changed node numbers do not affect
the comparison. It does not import `sparse_readout` or the optimized
`long_scores` builder. The one-hot property of feature rows remains a premise
from the front-end proof; this checker certifies the readout conditional on
those row constraints.
