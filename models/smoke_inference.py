#!/usr/bin/env python3
"""Run a one-input ONNX Runtime load and shape smoke test."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import onnxruntime as ort


MODEL = Path(__file__).resolve().parent / "artifacts" / "model.onnx"


def main() -> None:
    session = ort.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])
    values = {
        "input_ids": np.asarray([[101, 2023, 2003, 1037, 2204, 102]], dtype=np.int64),
        "attention_mask": np.ones((1, 6), dtype=np.int64),
    }
    logits = session.run(None, values)[0]
    if logits.shape != (1, 2) or logits.dtype != np.float32:
        raise RuntimeError(f"unexpected output shape/dtype {logits.shape}/{logits.dtype}")
    print(
        json.dumps(
            {
                "onnxruntime": ort.__version__,
                "provider": "CPUExecutionProvider",
                "input_ids": values["input_ids"].tolist(),
                "attention_mask": values["attention_mask"].tolist(),
                "logits_shape": list(logits.shape),
                "logits_dtype": str(logits.dtype),
                "logits": logits.tolist(),
                "purpose": "load and shape smoke only, not an accuracy or bit-exact reference",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
