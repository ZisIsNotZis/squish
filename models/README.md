# Frozen model assets

## Acquired checkpoint

`artifacts/model.onnx` is the published checkpoint `Intel/distilbert-base-uncased-finetuned-sst-2-english-int8-static-inc`, pinned to revision `bc1fc91ebe84493fdd44db19751fab7877779d02`. The model card describes a six-layer DistilBERT fine-tuned on SST-2 and post-training statically quantized to INT8. Its license is Apache-2.0.

The ONNX file is 92,874,949 bytes. Its SHA-256 is `85bd16e8a193cff6bc2fe330e96e6dcaf56332c59b05616dd4129a6d5b1e5a08`, matching the Hugging Face LFS object ID. ONNX Runtime 1.32.0 loads the model and reports int64 inputs `input_ids` and `attention_mask`, and a float32 `logits` output with two entries.

## Extracted discrete slices

`artifacts/position.bin` is the exact contiguous uint8 payload of ONNX initializer `distilbert.embeddings.position_embeddings.weight_quantized`. It has shape `[512, 768]`, is 393,216 bytes, and has SHA-256 `61bd21dae3926212a3e6f8dab5530121ebe855afe9c3988af913e63c31652ff8`. Its affine quantization metadata is scale `0.006585419178009033` and uint8 zero-point `145`, from initializers `onnx::Add_121_scale` and `onnx::Add_121_zero_point`. This table defines the complete finite lookup from a 9-bit position index to 768 quantized bytes, or 6,144 output bits. The bytes are the model's original stored codes, with no dequantization or re-encoding.

`artifacts/linear_weight.bin` is the exact contiguous int8 payload of the first `QLinearMatMul`, node `MatMul_146_quant`, initializer `onnx::MatMul_955_quantized`. It has shape `[768, 768]`, is 589,824 bytes, and has SHA-256 `7e91951ebbefeec9e5d74bd39dfe8a156464ba44fa8e7b07cb5a4e7224af6298`. Its per-output-channel float scales and int8 zero-points, as well as input and output quantization parameters, are recorded in `artifacts/extracted-metadata.json`.

Both slices and their metadata can be recreated from the pinned ONNX file with:

```sh
uv run --python 3.13 --with onnx python models/inspect_model.py
```

The script uses the model graph as the source of truth, checks the payload hashes in its report, and writes `artifacts/extracted-metadata.json`.

The ONNX Runtime CPU loading and output-shape smoke test is:

```sh
uv run --python 3.12 --with onnxruntime python squish/models/smoke_inference.py
```

It uses a synthetic token-ID sequence and reports logits. This is a load check only, not an accuracy result or a bit-exact oracle.

## Scope and limits

These assets provide real frozen quantized parameters and discrete submodules. They do not establish that the complete Transformer is a fully discrete function. The ONNX graph also contains float32 LayerNorm parameters and operations, float bias values, quantize/dequantize boundaries, fused `QAttention` and `BiasGelu` operators, and float32 output logits. The complete graph has 19 `QLinearMatMul` nodes, 6 `QAttention` nodes, 12 `SkipLayerNormalization` nodes, and 6 `BiasGelu` nodes.

ONNX's checker rejects the published graph because the default-domain `LayerNormalization` node is paired with the graph's opset 14 declaration. ONNX Runtime 1.32.0 nevertheless creates a CPU session successfully. The extraction script records the checker failure and continues so that the selected initializer slices remain inspectable. Full-graph execution and bit-exact semantics still need separate validation. No equivalence claim has yet been made between a compiler circuit and the ONNX operators.

## I-BERT candidate check

The public I-BERT candidates were checked first. Configs for `kssteven/ibert-roberta-base`, `kssteven/ibert-roberta-large`, and `kssteven/ibert-roberta-large-mnli` all set `quant_mode` to `false`. The base checkpoint is 501,212,779 bytes. Despite the broad integer-only description in its model card, its published weights are not a ready-to-use frozen quantized checkpoint. The card instructs users to enable quantization and continue quantization-aware fine-tuning. The original I-BERT repository README also notes that its integer operations were then executed with floating-point operations. These are recorded as rejected candidates for this initial discrete slice.

## Provenance

- [Intel model card](https://huggingface.co/Intel/distilbert-base-uncased-finetuned-sst-2-english-int8-static-inc)
- [Pinned ONNX file](https://huggingface.co/Intel/distilbert-base-uncased-finetuned-sst-2-english-int8-static-inc/blob/bc1fc91ebe84493fdd44db19751fab7877779d02/model.onnx)
- [I-BERT base model card](https://huggingface.co/kssteven/ibert-roberta-base)
- [I-BERT original repository](https://github.com/kssteven418/I-BERT)
- [I-BERT implementation in Transformers v4.40.2](https://github.com/huggingface/transformers/tree/v4.40.2/src/transformers/models/ibert)

## TBT and BiT candidate checks

Neither TBT nor BiT provides a directly downloadable, ready-to-run frozen low-bit checkpoint with a fully finite-precision integer inference definition in the cited official repositories.

### Ternary/Binary Transformer

The [official TBT repository](https://github.com/facebookresearch/Ternary_Binary_Transformer) describes itself as training code and was archived on 2025-01-01. Its README's downloadable model links are full-precision BART fine-tunes for XSUM and CNN/DailyMail. The run scripts start from those local full-precision models, pass weight and activation bit widths, and perform training. The GitHub repository has no releases. Score entries link to SharePoint locations, but those links did not provide an accessible checkpoint when checked.

The [TBT quantizer source](https://github.com/facebookresearch/Ternary_Binary_Transformer/blob/main/quant/utils_quant.py) keeps floating-point master weights and constructs floating-point quantized values during each forward pass. The linear layers call PyTorch floating-point linear operations, and attention uses floating-point batch matrix multiplication. Activation quantization uses floating-point reductions, scaling, rounding and division. This code can define a reproducible fake-quantized experiment when its software and input are fixed, but it does not publish a packed ternary/binary checkpoint or a full integer-only operator graph with fixed bit semantics.

The correct ACL Anthology paper is [Binary and Ternary Natural Language Generation](https://aclanthology.org/2023.acl-long.5/). The ACL identifier `2023.acl-long.710` supplied in the project brief is a different paper, [Effective Contrastive Weighting for Dense Query Expansion](https://aclanthology.org/2023.acl-long.710/).

### BiT

The [official BiT repository](https://github.com/facebookresearch/bit) likewise describes training code. Its README lists full-precision task-finetuned BERT checkpoints as model inputs and asks the user to set a local path and run training scripts. The repository's GitHub releases list is empty. The README does not link a downloadable BiT checkpoint.

The [BiT quantizer implementation](https://github.com/facebookresearch/bit/blob/main/transformer/utils_quant.py) retains ordinary floating-point parameter tensors and computes quantized floating-point tensors from learned clipping parameters. Its [BERT model implementation](https://github.com/facebookresearch/bit/blob/main/transformer/modeling_bert_quant.py) carries out attention with PyTorch matrix multiplications and includes softmax and other floating-point operations. The official code is useful for reproducing the binarization and distillation method, but does not provide a frozen bit-packed checkpoint or bit-exact integer-only full-model inference semantics.

These are candidate-screening conclusions from the official README, training scripts and quantizer code. They do not claim that a user could never export a discrete submodule from a locally trained TBT or BiT run. That would require selecting and freezing a particular checkpoint, resolving its quantizer and operator semantics, and preserving those artifacts as a separate model definition.

Authoritative sources:

- [TBT paper at ACL Anthology](https://aclanthology.org/2023.acl-long.5/)
- [TBT official repository and README](https://github.com/facebookresearch/Ternary_Binary_Transformer)
- [TBT training script for XSUM](https://github.com/facebookresearch/Ternary_Binary_Transformer/blob/main/scripts/run_xsum.sh)
- [TBT quantizer implementation](https://github.com/facebookresearch/Ternary_Binary_Transformer/blob/main/quant/utils_quant.py)
- [BiT paper](https://proceedings.neurips.cc/paper_files/paper/2022/file/5c1863f711c721648387ac2ef745facb-Paper-Conference.pdf)
- [BiT official repository and README](https://github.com/facebookresearch/bit)
- [BiT quantizer implementation](https://github.com/facebookresearch/bit/blob/main/transformer/utils_quant.py)
- [BiT quantized BERT implementation](https://github.com/facebookresearch/bit/blob/main/transformer/modeling_bert_quant.py)
