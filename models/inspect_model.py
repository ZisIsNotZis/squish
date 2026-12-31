#!/usr/bin/env python3
"""Inspect and extract discrete tables from the pinned ONNX model."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import onnx
from onnx import numpy_helper


ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "artifacts" / "model.onnx"
ARTIFACTS = ROOT / "artifacts"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_arrays(model: onnx.ModelProto) -> dict[str, object]:
    return {item.name: numpy_helper.to_array(item) for item in model.graph.initializer}


def save_raw(name: str, array: object) -> dict[str, object]:
    import numpy as np

    value = np.ascontiguousarray(array)
    path = ARTIFACTS / name
    path.write_bytes(value.tobytes(order="C"))
    return {
        "path": path.name,
        "shape": list(value.shape),
        "dtype": str(value.dtype),
        "byte_order": "not-applicable for integer table" if value.dtype.kind in "iu" else value.dtype.byteorder,
        "bytes": path.stat().st_size,
        "sha256": sha256(path),
    }


def scalar_or_list(value: object) -> object:
    import numpy as np

    array = np.asarray(value)
    if array.ndim == 0:
        return array.item()
    return array.tolist()


def main() -> None:
    import numpy as np

    model = onnx.load(MODEL)
    try:
        onnx.checker.check_model(model)
        checker_result = {"ok": True}
    except onnx.checker.ValidationError as exc:
        # The published graph uses the default-domain LayerNormalization op
        # while declaring opset 14. ONNX Runtime 1.32 loads it successfully.
        # Keep this compatibility issue visible instead of blocking extraction.
        checker_result = {"ok": False, "error": str(exc)}
    arrays = load_arrays(model)

    position = arrays["distilbert.embeddings.position_embeddings.weight_quantized"]
    position_metadata = {
        **save_raw("position.bin", position),
        "onnx_initializer": "distilbert.embeddings.position_embeddings.weight_quantized",
        "scale_initializer": "onnx::Add_121_scale",
        "scale": scalar_or_list(arrays["onnx::Add_121_scale"]),
        "zero_point_initializer": "onnx::Add_121_zero_point",
        "zero_point": scalar_or_list(arrays["onnx::Add_121_zero_point"]),
        "quantized_axis": None,
    }

    first_qlinear = next(node for node in model.graph.node if node.op_type == "QLinearMatMul")
    weight_name = first_qlinear.input[3]
    weight = arrays[weight_name]
    linear_metadata = {
        **save_raw("linear_weight.bin", weight),
        "node": first_qlinear.name,
        "operator": "QLinearMatMul",
        "onnx_initializer": weight_name,
        "input_scale_initializer": first_qlinear.input[1],
        "input_scale": scalar_or_list(arrays[first_qlinear.input[1]]),
        "input_zero_point_initializer": first_qlinear.input[2],
        "input_zero_point": scalar_or_list(arrays[first_qlinear.input[2]]),
        "weight_scale_initializer": first_qlinear.input[4],
        "weight_scale": scalar_or_list(arrays[first_qlinear.input[4]]),
        "weight_zero_point_initializer": first_qlinear.input[5],
        "weight_zero_point": scalar_or_list(arrays[first_qlinear.input[5]]),
        "output_scale_initializer": first_qlinear.input[6],
        "output_scale": scalar_or_list(arrays[first_qlinear.input[6]]),
        "output_zero_point_initializer": first_qlinear.input[7],
        "output_zero_point": scalar_or_list(arrays[first_qlinear.input[7]]),
        "node_inputs": list(first_qlinear.input),
        "node_outputs": list(first_qlinear.output),
    }

    report = {
        "model": {
            "path": str(MODEL.relative_to(ROOT)),
            "bytes": MODEL.stat().st_size,
            "sha256": sha256(MODEL),
            "ir_version": model.ir_version,
            "opsets": [{"domain": item.domain, "version": item.version} for item in model.opset_import],
            "node_count": len(model.graph.node),
            "operator_counts": dict(sorted(__import__("collections").Counter(node.op_type for node in model.graph.node).items())),
            "initializer_count": len(model.graph.initializer),
            "initializer_dtype_counts": {
                str(key): value
                for key, value in sorted(
                    __import__("collections").Counter(item.data_type for item in model.graph.initializer).items()
                )
            },
            "onnx_checker": checker_result,
            "inputs": [
                {"name": value.name, "element_type": value.type.tensor_type.elem_type,
                 "shape": [dim.dim_value or dim.dim_param for dim in value.type.tensor_type.shape.dim]}
                for value in model.graph.input
            ],
            "outputs": [
                {"name": value.name, "element_type": value.type.tensor_type.elem_type,
                 "shape": [dim.dim_value or dim.dim_param for dim in value.type.tensor_type.shape.dim]}
                for value in model.graph.output
            ],
        },
        "position_embedding": position_metadata,
        "first_quantized_linear": linear_metadata,
    }
    (ARTIFACTS / "extracted-metadata.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
