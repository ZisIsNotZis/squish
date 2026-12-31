# Dyck-1 AIG strict lower bound

The exact 15-bit model table has SHA-256 `7ab04656adbb44939ed352a0cf41f8e22accbad1dc269f86eba5798a55f48098`. Its 30 output bits produce **23** distinct Boolean functions modulo complementation. **2** classes are already primary inputs or constants, leaving **21** distinct non-input output functions.

Each distinct non-input output function needs its own AND node in an AIG, since an AIG edge can complement a node at no cost but cannot turn one node into a different truth function. This gives the existing lower bound of **21** gates.

## Why 22 gates cannot suffice

Assume a circuit has at most 22 gates. Twenty-one distinct nodes are already required to produce the 21 non-input output classes, leaving at most one additional node. Call its truth function `h`.

Every AIG node is an AND of two possibly complemented signals. With only this one extra node, its fanins can only have classes among primary inputs and output functions. We enumerate every possible `h` from all such pairs. For each one, we give `h` to the circuit for free, along with all primary inputs, then repeatedly add every output class that is one AND of currently available signals. Giving `h` for free and allowing all output classes as possible fanins when enumerating it relaxes the real acyclic problem, so failure here rules out every real 22-gate circuit.

The exact search exhausts **2147** possible helper functions. Its best case builds only **3** of 21 target classes. No helper completes the set. Therefore 22 gates are impossible and the strict lower bound is **23 AND gates**.

The small sanity check recovers the exact two-gate dependency chain `x AND y`, then `(x AND y) AND z`.

This bound applies to the frozen oracle table. It leaves a large gap to the current 1068-gate upper bound and makes no global-optimality claim.
