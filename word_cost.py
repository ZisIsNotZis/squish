# /// script
# dependencies = ["onnx==1.24.0", "numpy==2.6.0"]
# ///
"""Bit-level AIG proxy for the fixed six-layer QKV subset-sum experiment."""
from pathlib import Path
import hashlib
import json
import numpy as np
import onnx
from onnx import numpy_helper

MODEL = Path('models/artifacts/model.onnx')
SHA = '85bd16e8a193cff6bc2fe330e96e6dcaf56332c59b05616dd4129a6d5b1e5a08'
WIDTHS = (8, 12, 16)


def signed_width(lo: int, hi: int) -> int:
    """Smallest two's-complement width representing the closed integer range."""
    if lo > hi:
        raise ValueError(f'empty interval [{lo},{hi}]')
    w = 1
    while lo < -(1 << (w - 1)) or hi >= (1 << (w - 1)):
        w += 1
    return w


def full_adder_cost(width: int) -> int:
    """Ripple AIG: HA LSB, full-adder interior, two-XOR MSB sum."""
    if width <= 0:
        raise ValueError('width must be positive')
    if width == 1:
        return 3  # XOR, carry is discarded
    return 9 * width - 8  # XOR=3 AIG ANDs; HA=4, interior FA=9, MSB XOR pair=6


def add_interval_cost(a: tuple[int, int], b: tuple[int, int]) -> tuple[tuple[int, int], int]:
    out = (a[0] + b[0], a[1] + b[1])
    w = signed_width(*out)
    return out, full_adder_cost(w)


def shifted_add_cost(out_interval: tuple[int, int], shift: int) -> int:
    """Ripple add/subtract from the first nonzero shifted bit; low bits pass."""
    active_width = signed_width(*out_interval) - shift
    if active_width < 1:
        raise ValueError(('invalid shift', out_interval, shift))
    return full_adder_cost(active_width)


def negate_cost(width: int) -> int:
    """Two's-complement negate via invert plus carry-in one; inversion is free."""
    if width <= 1:
        return 0
    return 4 * width - 5


def verify_templates() -> dict:
    """Exhaustively compare bit templates with integer addition on small widths."""
    from aig import Graph

    def build_add(g: Graph, aa: list[int], bb: list[int]) -> list[int]:
        if len(aa) != len(bb) or not aa:
            raise ValueError('adder operands must have equal positive width')
        sums = []
        carry = 0
        for bit in range(len(aa)):
            p = g.xor(aa[bit], bb[bit])
            if bit == 0:
                sums.append(p)
                if len(aa) > 1:
                    carry = g.and_(aa[bit], bb[bit])
            else:
                sums.append(g.xor(p, carry))
                if bit < len(aa)-1:
                    carry = g.or_(g.and_(aa[bit], bb[bit]), g.and_(p, carry))
        return sums

    cases = 0
    graph_cases = 0
    gate_counts = {}
    # Independent bit-level full-adder evaluator, including signed interpretation.
    for wa in range(1, 6):
        for wb in range(1, 6):
            for sa in range(-(1 << (wa-1)), 1 << (wa-1)):
                for sb in range(-(1 << (wb-1)), 1 << (wb-1)):
                    w = signed_width(sa + sb, sa + sb)
                    # Check the full-adder identity per bit (carry out is discarded).
                    mask_a, mask_b = (1 << wa)-1, (1 << wb)-1
                    aa, bb = sa & mask_a, sb & mask_b
                    out, carry = 0, 0
                    for bit in range(w):
                        av = (aa >> min(bit, wa-1)) & 1
                        bv = (bb >> min(bit, wb-1)) & 1
                        z = av ^ bv ^ carry
                        carry = (av & bv) | (av & carry) | (bv & carry)
                        out |= z << bit
                    signed_out = out - (1 << w) if out >> (w-1) else out
                    if signed_out != sa + sb:
                        raise AssertionError((wa, wb, sa, sb, w, signed_out))
                    cases += 1
    for w in range(1, 17):
        g = Graph(2*w, share=False)
        aa, bb = g.inputs[:w], g.inputs[w:]
        sums = build_add(g, aa, bb)
        gate_counts[str(w)] = len(g.nodes)
        if len(g.nodes) != full_adder_cost(w):
            raise AssertionError(('Graph AIG count', w, len(g.nodes), full_adder_cost(w)))
    for w in range(1, 6):
        g = Graph(2*w, share=False)
        aa, bb = g.inputs[:w], g.inputs[w:]
        aext = aa + [aa[-1]]
        bext = bb + [bb[-1]]
        sums = build_add(g, aext, bext)
        for assignment in range(1 << (2*w)):
            vals = [0] + [(assignment >> i) & 1 for i in range(2*w)]
            def lit_value(lit: int) -> int:
                return vals[lit // 2] ^ (lit & 1)
            for a, b in g.nodes:
                vals.append(lit_value(a) & lit_value(b))
            raw = sum(lit_value(lit) << bit for bit, lit in enumerate(sums))
            expected = signed(assignment & ((1 << w)-1), w) + signed(assignment >> w, w)
            if raw != expected & ((1 << (w+1))-1):
                raise AssertionError(('Graph adder semantics', w, assignment, raw, expected))
            graph_cases += 1
    return {'signed_add_cases': cases, 'graph_semantic_cases': graph_cases,
            'graph_template_widths': gate_counts, 'verified': True,
            'scope': 'exhaustive signed arithmetic and unshared Graph output semantics/node counts; not global AIG minimality'}


def signed(bits: int, width: int) -> int:
    sign = 1 << (width - 1)
    return bits - (1 << width) if bits & sign else bits


def support_dag_costs(width: int, flags: np.ndarray, zero_point: int) -> tuple[int, int, int]:
    """Return (node count, signed byte-adder AIG cost, live support count)."""
    parent = np.arange(1 << width, dtype=np.uint32)
    parent &= parent - 1
    # Closure already includes singleton supports and every recursive parent.
    ids = np.flatnonzero(flags)
    cardinality = np.fromiter((int(x).bit_count() for x in ids), dtype=np.uint8, count=len(ids))
    nontrivial = ids[cardinality > 1]
    # Each key sums the same centered input bytes, reused by all coefficient planes.
    n = len(nontrivial)
    hist = np.bincount(cardinality[cardinality > 1], minlength=width+1)
    costs = sum(int(hist[c]) * full_adder_cost(
        signed_width(-zero_point*c, (255-zero_point)*c)) for c in range(2, width+1))
    return n, costs, len(ids)


def closure_for_codes(codes: np.ndarray, width: int) -> np.ndarray:
    """All subset keys used by any output/bitplane of one Q/K/V projection."""
    flags = np.zeros(1 << width, dtype=bool)
    flags[codes.reshape(-1)] = True
    # A key includes every recursively needed parent.
    for bit in range(width):
        stride = 1 << bit
        flags[::2*stride] |= flags[stride::2*stride]
    flags[0] = False
    return flags


def block_combine_metrics(codes: np.ndarray, width: int, zero_point: int) -> dict:
    """Sequential block and signed weight-plane recombination using exact ranges."""
    # codes: (blocks, outputs, 8), packed support masks.
    blocks, outputs, planes = codes.shape
    adds = 0
    aig = 0
    plane_adds = 0
    plane_aig = 0
    max_width = 0
    width_hist: dict[str, int] = {}
    for out_i in range(outputs):
        plane_terms = []
        for plane in range(planes):
            counts = [int(x).bit_count() for x in codes[:, out_i, plane] if x]
            if len(counts) < 2:
                if not counts:
                    plane_terms.append(None)
                    continue
            sign = -128 if plane == 7 else (1 << plane)
            acc = (-zero_point*counts[0], (255-zero_point)*counts[0])
            for count in counts[1:]:
                term = (-zero_point*count, (255-zero_point)*count)
                acc, gates = add_interval_cost(acc, term)
                aig += gates
                adds += 1
                aw = signed_width(*acc)
                max_width = max(max_width, aw)
                width_hist[str(aw)] = width_hist.get(str(aw), 0) + 1
            scaled = ((acc[0]*sign, acc[1]*sign) if sign > 0
                      else (acc[1]*sign, acc[0]*sign))
            plane_terms.append((scaled, plane, acc))
        total = None
        for term in plane_terms:
            if term is None:
                continue
            scaled, plane, unscaled = term
            shift = 7 if plane == 7 else plane
            if total is None:
                total = scaled
                if plane == 7:
                    plane_aig += negate_cost(signed_width(*unscaled))
            else:
                combined = (total[0] + scaled[0], total[1] + scaled[1])
                gates = shifted_add_cost(combined, shift)
                total = combined
                plane_adds += 1
                plane_aig += gates
    return {'word_additions': adds, 'aig_and': aig, 'max_width': max_width,
            'adder_width_histogram': width_hist,
            'weight_plane_recombine': {'word_additions': plane_adds, 'aig_and': plane_aig},
            'method': 'left-to-right blocks then planes 0..7; exact centered-byte signed intervals'}


def cost_one(w: np.ndarray, width: int, zero_point: int) -> dict:
    if 768 % width:
        raise ValueError(f'block width {width} does not partition 768 rows')
    # reinterpret int8 as uint8 and encode each coefficient bitplane's lane set.
    bits = np.unpackbits(w.view(np.uint8)[..., None], axis=2, bitorder='little')
    lane_codes = (np.einsum('abcd,b->acd', bits.reshape(-1, width, 2304, 8),
                            1 << np.arange(width, dtype=np.uint32), optimize=True)
                  .astype(np.uint32))
    separate_nodes = separate_aig = shared_nodes = shared_aig = 0
    combine_aig = combine_adds = 0
    plane_aig = plane_adds = 0
    combine_hist: dict[str, int] = {}
    for block_codes in lane_codes:
        proj_flags = [closure_for_codes(pc, width) for pc in np.split(block_codes, 3, axis=0)]
        for flags in proj_flags:
            n, g, _ = support_dag_costs(width, flags, zero_point)
            separate_nodes += n
            separate_aig += g
        union = np.logical_or.reduce(proj_flags)
        n, g, _ = support_dag_costs(width, union, zero_point)
        shared_nodes += n
        shared_aig += g
    cmb = block_combine_metrics(lane_codes, width, zero_point)
    combine_aig = cmb['aig_and']
    combine_adds = cmb['word_additions']
    plane_aig = cmb['weight_plane_recombine']['aig_and']
    plane_adds = cmb['weight_plane_recombine']['word_additions']
    combine_hist = cmb['adder_width_histogram']
    return {'independent_qkv': {'subset_nodes': separate_nodes,
                                'aig_and': separate_aig},
            'shared_qkv': {'subset_nodes': shared_nodes,
                           'aig_and': shared_aig},
            'block_intercombine': {'word_additions': combine_adds,
                                   'aig_and': combine_aig,
                                   'weight_plane_recombine': {'word_additions': plane_adds,
                                                              'aig_and': plane_aig},
                                   'adder_width_histogram': combine_hist,
                                   'ordering': 'blocks ascending; per output and weight bitplane'},
            'aig_and_total_independent': separate_aig + combine_aig + plane_aig,
            'aig_and_total_shared': shared_aig + combine_aig + plane_aig}


def run() -> None:
    if hashlib.sha256(MODEL.read_bytes()).hexdigest() != SHA:
        raise ValueError('checkpoint SHA mismatch')
    verification = verify_templates()
    graph = onnx.load(MODEL).graph
    init = {a.name: a for a in graph.initializer}
    layers = []
    for node in graph.node:
        if node.op_type != 'QAttention':
            continue
        w, xz, wz = [numpy_helper.to_array(init[node.input[j]]) for j in (1, 6, 7)]
        if w.shape != (768, 2304) or w.dtype != np.int8 or wz.item() != 0 or xz.dtype != np.uint8:
            raise ValueError(f'unsupported QKV node {node.name}')
        seed = 1742 + len(layers)
        shuffled = np.random.default_rng(seed).permuted(w, axis=0)
        layer = {'node': node.name, 'source': node.input[0],
                 'weight_sha256': hashlib.sha256(w.tobytes()).hexdigest(),
                 'input_zero': int(xz.item()), 'shuffle_seed': seed,
                 'input_abs_bound': max(int(xz.item()), 255-int(xz.item())),
                 'block_widths': {}}
        for bw in WIDTHS:
            layer['block_widths'][str(bw)] = {
                label: cost_one(weights, bw, int(xz.item())) for label, weights in
                (('original', w), ('shuffle', shuffled))}
        layers.append(layer)
    if len(layers) != 6:
        raise ValueError(f'expected 6 layers, got {len(layers)}')
    summary = {}
    for bw in WIDTHS:
        summary[str(bw)] = {}
        for mode in ('original', 'shuffle'):
            vals = [layer['block_widths'][str(bw)][mode] for layer in layers]
            sep_nodes = sum(v['independent_qkv']['subset_nodes'] for v in vals)
            joint_nodes = sum(v['shared_qkv']['subset_nodes'] for v in vals)
            block_words = sum(v['block_intercombine']['word_additions'] for v in vals)
            plane_words = sum(v['block_intercombine']['weight_plane_recombine']['word_additions'] for v in vals)
            summary[str(bw)][mode] = {
                'subset_additions_independent': sep_nodes,
                'subset_additions_shared': joint_nodes,
                'block_word_additions': block_words,
                'weight_plane_word_additions': plane_words,
                'word_total_independent': sep_nodes + block_words + plane_words,
                'word_total_shared': joint_nodes + block_words + plane_words,
                'aig_and_total_independent': sum(v['aig_and_total_independent'] for v in vals),
                'aig_and_total_shared': sum(v['aig_and_total_shared'] for v in vals),
            }
    report = {'model_sha256': SHA, 'numpy': np.__version__,
              'template': {'xor_aig_and': 3, 'and_aig_and': 1,
                           'half_adder': 4, 'full_adder': 9,
                           'scope': 'ripple AIG template; no ABC rewriting or global logic sharing',
                           'verification': verification},
              'width_semantics': {
                  'input': 'uint8 quantized activation centered by input_zero; every byte in [0,255]',
                  'bitplanes': 'eight weight-coefficient planes; they reuse the same centered-input support-sum DAG',
                  'block_subtotal': 'signed sum of selected centered uint8 inputs, interval [-zero_point*k,(255-zero_point)*k]',
                  'signed_weight': 'weight byte reconstructed as sum(bit0..6 * 2^bit) - bit7 * 128',
                  'sign_extension': 'two\'s-complement operands are sign-extended to exact output interval width; extensions are wires',
                  'bounds': 'input-centered absolute value <= 255; global dot bound <= 255*768*255 < 2^31'},
              'summary': summary, 'layers': layers}
    Path('results/dense/word_cost.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    run()
