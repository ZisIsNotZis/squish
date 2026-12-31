# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = ["numpy==2.2.6", "pandas==2.2.3"]
# ///
"""Exhaustively evaluate Princeton's original dyck1.run on binary brackets.

`n` counts the fixed ``<s>`` prefix plus the brackets, so it has n-1 bits.
Input bit i selects token i+1 after the fixed prefix. Bit 0 is ``(``
and bit 1 is ``)``.  Output files contain one concatenated F/P/T prediction
string per input, ordered by the integer value of the input bits.
"""
from __future__ import annotations

import argparse
import ast
import contextlib
import hashlib
import importlib.util
import io
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
import time

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "dyck1.py"
WEIGHTS = HERE / "dyck1_weights.csv"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def audit_source() -> None:
    """Reject unexpected imports or obvious dynamic/process escape calls."""
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    allowed = {"numpy", "pandas"}
    dangerous = {"eval", "exec", "compile", "__import__", "system", "popen"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            if any(alias.name.split(".")[0] not in allowed for alias in node.names):
                raise RuntimeError("unexpected import in original model source")
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] not in allowed:
                raise RuntimeError("unexpected from-import in original model source")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in dangerous:
                raise RuntimeError(f"unexpected dynamic/process call: {node.func.id}")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in dangerous:
                raise RuntimeError(f"unexpected dynamic/process call: {node.func.attr}")


def load_original_run():
    """Load unchanged `run`, caching the immutable dataframe per worker.

    The source has an unguarded demonstration loop, whose stdout is suppressed
    during import. The model function itself is not edited. Caching avoids
    reparsing the same 610-row CSV on each of the 32,768 calls.
    """
    frame = pd.read_csv(WEIGHTS, index_col=[0, 1], dtype={"feature": str})
    original_read_csv = pd.read_csv
    suffix = "programs/rasp_categorical_only/dyck1/dyck1_weights.csv"

    def cached_read_csv(path, *args, **kwargs):
        if str(path).replace("\\", "/").endswith(suffix):
            return frame
        return original_read_csv(path, *args, **kwargs)

    pd.read_csv = cached_read_csv
    spec = importlib.util.spec_from_file_location("princeton_dyck1_original", SOURCE)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load original model source")
    module = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(io.StringIO()):
        spec.loader.exec_module(module)
    if not callable(getattr(module, "run", None)):
        raise RuntimeError("original source did not define run")
    return module.run


def evaluate_chunk(task: tuple[int, int, int]) -> tuple[int, list[str]]:
    n, start, stop = task
    bracket_count = n - 1
    run = load_original_run()
    values: list[str] = []
    for x in range(start, stop):
        tokens = ["<s>"] + [")" if (x >> i) & 1 else "(" for i in range(bracket_count)]
        predicted = run(tokens)
        if len(predicted) != n or predicted[0] != "<s>":
            raise RuntimeError(f"bad output shape for n={n}, x={x}")
        body = "".join(predicted[1:])
        if len(body) != bracket_count or any(label not in "FPT" for label in body):
            raise RuntimeError(f"bad F/P/T prediction for n={n}, x={x}: {body!r}")
        values.append(body)
    return start, values


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("n", type=int, choices=(8, 16))
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if not 1 <= args.workers <= 8:
        parser.error("--workers must be in [1, 8]")
    audit_source()
    count = 1 << (args.n - 1)
    workers = min(args.workers, count)
    width = (count + workers - 1) // workers
    tasks = [(args.n, start, min(start + width, count)) for start in range(0, count, width)]
    result: list[str | None] = [None] * count
    started = time.perf_counter()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for start, values in pool.map(evaluate_chunk, tasks):
            result[start : start + len(values)] = values
    if any(value is None for value in result):
        raise RuntimeError("incomplete exhaustive enumeration")
    output = HERE / f"oracle{args.n}.txt"
    temporary = output.with_suffix(output.suffix + ".tmp")
    temporary.write_text("\n".join(result) + "\n", encoding="ascii")
    temporary.replace(output)
    print(f"source={SOURCE.name} sha256={sha256(SOURCE)}")
    print(f"weights={WEIGHTS.name} sha256={sha256(WEIGHTS)}")
    print(f"python={sys.version.split()[0]} numpy={np.__version__} pandas={pd.__version__}")
    print(f"n={args.n} assignments={count} workers={workers}")
    print("input=integer-ascending; bit_i: 0='(', 1=')'; n includes fixed <s>")
    print("implementation=untouched run(tokens); cached CSV dataframe per worker")
    print(f"output={output.name} lines={len(result)} sha256={sha256(output)}")
    print(f"elapsed_seconds={time.perf_counter() - started:.3f}")


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
