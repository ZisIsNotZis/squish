"""Exact long-context extension of the frozen Dyck-1 categorical model.

Positions repeat modulo 16, including BOS at position zero.  Attention remains
causal over the full prefix.  The upstream model source and frozen CSV are
loaded verbatim except for the position-label construction; attention lookup
is replaced by an equivalent linear-prefix implementation.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
from pathlib import Path
from decimal import Decimal

import pandas as pd

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "models/dyck/dyck1.py"
WEIGHTS = ROOT / "models/dyck/dyck1_weights.csv"
SCALE = 10**11


def _load():
    frame = pd.read_csv(WEIGHTS, index_col=[0, 1], dtype=str)
    for col in ("F", "P", "T"):
        frame[col] = frame[col].map(lambda x: int(Decimal(x) * SCALE))
    text = SOURCE.read_text(encoding="utf-8")
    text = text.replace("positions = list(range(len(tokens)))", "positions = [i % 16 for i in range(len(tokens))]")
    text = text.replace("import pandas as pd", "# pandas supplied by exact readout proxy")
    spec = importlib.util.spec_from_file_location("long_dyck_reference", SOURCE)
    module = importlib.util.module_from_spec(spec)
    class PandasProxy:
        def __getattr__(self, name):
            return getattr(pd, name)

        @staticmethod
        def read_csv(path, *args, **kwargs):
            if str(path).replace("\\", "/").endswith("dyck1_weights.csv"):
                return frame
            return pd.read_csv(path, *args, **kwargs)

    module.pd = PandasProxy()
    with contextlib.redirect_stdout(io.StringIO()):
        exec(compile(text, str(SOURCE), "exec"), module.__dict__)
    def select_closest(keys, queries, predicate):
        # Preserve the source's unusual self-match score: len(matches), not 0.
        # Keep each value's latest prior index, current-index flag, and count.
        latest = {}
        previous = {}
        counts = {}
        out = []
        for i, q in enumerate(queries):
            v = keys[i]
            if v in latest:
                previous[v] = latest[v]
                counts[v] += 1
            else:
                counts[v] = 1
            latest[v] = i
            match_count = sum(counts[value] for value in counts if predicate(q, value))
            best = None
            chosen = None
            for value in counts:
                if not predicate(q, value):
                    continue
                candidates = []
                if latest[value] == i:
                    if value in previous:
                        candidates.append(previous[value])
                    candidates.append(i)
                else:
                    candidates.append(latest[value])
                for j in candidates:
                    score = match_count if j == i else i - j
                    pair = (score, j)
                    if best is None or pair < best:
                        best, chosen = pair, j
            if chosen is None:
                chosen = 0
            out.append(chosen)
        return out

    module.select_closest = select_closest
    module.aggregate = lambda attention, values: [values[j] for j in attention]
    return module.run


_run = _load()


def predict(bits: list[int]) -> list[int]:
    """Return F/P/T as 0/1/2 for bracket bits; 0='(', 1=')'."""
    if any(bit not in (0, 1) for bit in bits):
        raise ValueError("bits must contain only 0 and 1")
    tokens = ["<s>"] + [")" if bit else "(" for bit in bits]
    pred = _run(tokens)
    return [{"F": 0, "P": 1, "T": 2}[x] for x in pred[1:]]
