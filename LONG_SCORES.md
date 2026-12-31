# Extended Dyck score arithmetic

`long_scores.py` provides an exact readout builder for 39 one-hot rows of
`(literal, (F, P, T))` integer scores. It computes `F-P` and `P-T`, then
derives `F-T` by addition. The returned two literals encode P and T using CSV order F, P, T to resolve ties.

The builder folds equal and complemented literals into signed coefficients
and a constant. It uses a shared two's-complement width chosen from the
maximum possible absolute difference for all three class pairs. A carry-save
bit heap followed by a ripple adder computes each exact difference. Since
the width exceeds the magnitude bound, modular representation cannot
overflow into an incorrect sign. Construction is polynomial in the encoded
coefficient bit count and does not enumerate assignments.

An independent randomized check used rows represented by `x` and `!x`,
random signed score triples, direct AIG evaluation, and Python integer score
sums. It checked 2,000 assignments and all strict, tie-free classifications.
One-hotness itself remains the caller's certified precondition.

The 16,384-token heap circuit cost 447,551,478 gates versus 241,444,285
for the sparse baseline. The shared 64 test lanes agreed, but the heap was
discarded on cost before independent proof. Only the sparse construction
and its verified rewrites enter the accepted bounds.
