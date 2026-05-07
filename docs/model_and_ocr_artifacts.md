# Model and OCR Artifact Boundary

This code release directly supports dataset validation, canonical JSON
validation, deterministic scoring, and data construction audits. It does not
vendor OCR engine binaries, OCR model caches, open VLM weights, LoRA
training runs, closed-model credentials, raw model outputs, or large run
artifacts. It does include one small optional D-SFT LoRA adapter artifact for
exact checkpoint inference.

## OCR Sources

The formal OCR methods use ordinary OCR outputs, not VLM or MLLM
transcription.

OCR-1:

- Engine: PaddleOCR
- Observed packages: `paddleocr==3.5.0`, `paddlepaddle==3.2.2`
- Observed OCR version: PP-OCRv5
- Observed detector: `PP-OCRv5_server_det`
- Observed recognizer: `en_PP-OCRv5_mobile_rec`
- Language: `en`
- Line ordering: PaddleOCR returned recognition order

OCR-2:

- Engine: Tesseract OCR
- Observed binary: `5.5.0.20241111`
- Observed Python wrapper: `pytesseract==0.3.13`
- Language: `eng`
- Settings: OEM `3`, PSM `6`
- Line ordering: Tesseract TSV block, paragraph, line, word order

The OCR models/binaries are not provided in this repository. A reproducer must
install the OCR engines separately or provide a frozen OCR artifact bundle with
the same run manifests and checksums.

Observed package install shape:

```bash
python -m pip install paddleocr==3.5.0 paddlepaddle==3.2.2 pytesseract==0.3.13
```

Tesseract itself is a system binary and must be installed outside Python. The
path to the binary should be recorded in a local run manifest, not committed as
a machine-specific path.

## Open VLM / D-SFT Model

The D-SFT LoRA method is based on:

- Base model: `Qwen/Qwen2-VL-2B-Instruct`
- Public model page: `https://huggingface.co/Qwen/Qwen2-VL-2B-Instruct`
- Official code: `https://github.com/QwenLM/Qwen2-VL`
- Observed Hugging Face snapshot revision:
  `895c3a49bc3fa70a340399125c650a463535e71c`

Example base-model download:

```bash
huggingface-cli download Qwen/Qwen2-VL-2B-Instruct \
  --revision 895c3a49bc3fa70a340399125c650a463535e71c \
  --local-dir /path/to/Qwen2-VL-2B-Instruct
```

If using a local directory instead of the Hugging Face cache, set the model
configuration's `base_model_id` to that local directory.

The D-SFT LoRA checkpoint is not embedded in the dataset archive. For exact
checkpoint-based reproduction, use the adapter artifact committed under
`artifacts/`:

- Artifact: `artifacts/d_sft_qwen2vl_lora_checkpoint-final_release_v1.zip`
- Size: `36317308` bytes
- SHA256: `EA21A19B9813F00DA5D633D4D31FB4C45276EEB56658A5DF076BCA9DF081EC09`
- Internal checkpoint directory:
  `d_sft_qwen2vl_lora_checkpoint-final_release_v1/`

The adapter artifact contains an anonymized `README.md`,
`artifact_manifest.json`, `adapter_config.json`, `adapter_model.safetensors`,
processor/tokenizer files, and no base model weights. Training from the
released auxiliary SFT data is also possible in a separate GPU environment.

## D-SFT Training Contract

Observed method shape:

- Full-chart PNG plus D-SFT prompt to canonical JSON
- Base model loaded in 4-bit NF4
- LoRA adapter with `r=8`, `lora_alpha=16`, `lora_dropout=0.05`
- Target modules: `q_proj`, `k_proj`, `v_proj`, `o_proj`, `gate_proj`,
  `up_proj`, `down_proj`
- Seed: `260428`
- Epochs: `1`
- Per-device batch size: `1`
- Gradient accumulation: `8`
- Learning rate: `0.0002`
- Max sequence length: `4096`
- Checkpoint selection: lowest dev loss on the 100-sample dev split

Prediction-time contract:

- Inputs: full-chart image and frozen D-SFT prompt
- Forbidden during prediction: OCR text, field candidates, raw CIFP/424,
  target JSON, score files, human answers, and other method predictions
- Generation: greedy decoding, `do_sample=false`
- Max new tokens: `1536`
- Output parser: strict JSON only

After predictions are written, score them with
`scripts/eval/score_formal300.py`.

The dataset package contains GPU helper scripts under
`scripts/reproducibility_helpers/`. Prepare a formal300 helper manifest from
this code repository before calling those scripts:

```bash
python scripts/models/prepare_d_sft_inference_manifest.py \
  --dataset-root "$DATASET_ROOT" \
  --split test \
  --output outputs/d_sft_formal300_test_manifest.jsonl
```

Then run the dataset-package GPU inference helper with explicit paths. Do not
rely on script defaults:

```bash
python "$DATASET_ROOT/scripts/reproducibility_helpers/d_sft_infer_qwen2vl_lora.py" \
  --config /path/to/local_d_sft_inference_config.json \
  --checkpoint /path/to/checkpoint-final \
  --manifest outputs/d_sft_formal300_test_manifest.jsonl \
  --schema schemas/missed_approach_leg.schema.json \
  --output-root /path/to/model_run_outputs \
  --run-id d_sft_formal300_test
```

The local D-SFT config should point `base_model_id` to the downloaded base
model or to a populated Hugging Face cache. Its prompt path should point to the
dataset package's `sft/prompts/d_sft_image_to_canonical.v2.md`.

To train the LoRA yourself from the released auxiliary SFT split:

```bash
python "$DATASET_ROOT/scripts/reproducibility_helpers/d_sft_train_qwen2vl_lora.py" \
  --config "$DATASET_ROOT/sft/configs/d_sft_training_config.a6000.json" \
  --output-root /path/to/d_sft_training_run \
  --run-id d_sft_train500_dev100
```

Use `--dry-run` for a small wiring check. The default config expects the base
model to be available through the Hugging Face cache or through a local config
edit of `model.base_model_id`.

## Environment Status

The deterministic scoring environment is frozen in
`environments/core-cpu.lock.txt`.

The OCR and D-SFT environments are recorded as observed method environments,
not as complete lock files:

- `environments/ocr-observed.txt`
- `environments/d-sft-qwen2vl-lora.observed.txt`

These records are enough to state the intended engines and package versions.
They are not a substitute for a complete `conda env export` or `pip freeze`
from the original model run.
