# Environments

This release separates the deterministic benchmark environment from optional
model-running environments.

## Core CPU Environment

Use this for dataset validation, canonical JSON validation, deterministic
field scoring, split recreation, CIFP target rebuilding, and cross-cycle pilot
audits.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

For a frozen install, use:

```bash
python -m pip install -r environments/core-cpu.lock.txt
```

The core scripts are CPU-only and do not require model weights, API keys, OCR
engines, CUDA, or internet access after the dataset has been downloaded.

## OCR Baseline Environment

OCR baselines are not packaged as a runnable OCR pipeline in this code snapshot.
The recorded ordinary OCR sources are:

- OCR-1: PaddleOCR PP-OCRv5, observed with `paddleocr==3.5.0` and
  `paddlepaddle==3.2.2`.
- OCR-2: Tesseract OCR `5.5.0.20241111`, observed through
  `pytesseract==0.3.13`.

The OCR engines, model caches, and frozen OCR text artifacts are not provided
in this repository. See `environments/ocr-observed.txt` and
`docs/model_and_ocr_artifacts.md`.

The benchmark scoring interface for OCR-derived methods is the same as every
other method: write canonical JSON predictions and run
`scripts/eval/score_formal300.py`.

## Open VLM Inference Environment

Open VLM runs require a separate GPU environment because CUDA, PyTorch wheels,
model weights, and quantization libraries are platform-specific. This artifact
does not vendor model weights.

Expected workflow:

1. Download the selected open VLM from its official model registry. For the
   D-SFT LoRA method, the observed base model is
   `Qwen/Qwen2-VL-2B-Instruct` at snapshot
   `895c3a49bc3fa70a340399125c650a463535e71c`.
2. Run the method-specific inference script from the model-release or training
   artifact.
3. Save one canonical prediction JSON per `chart_id`, or a JSONL file with
   `chart_id` on every row.
4. Score with `scripts/eval/score_formal300.py`.

Freeze the exact GPU environment in the final public method artifact with:

```bash
python -m pip freeze > environments/open-vlm.actual-freeze.txt
```

## D-SFT / Fine-Tuning Environment

Fine-tuning is intentionally separate from the deterministic scoring code. The
observed D-SFT environment is recorded in
`environments/d-sft-qwen2vl-lora.observed.txt`, but this is not a complete
lock file. A complete D-SFT reproduction needs:

- the auxiliary SFT train/dev split from the dataset package;
- the base open VLM checkpoint;
- LoRA/PEFT training dependencies;
- a GPU runtime declaration, including CUDA, driver, PyTorch, transformers,
  PEFT, and quantization versions;
- a training config and run manifest that states the formal test targets were
  not used for training.

Dataset-package helper scripts under `sft/` and
`scripts/reproducibility_helpers/` are the expected place for D-SFT data prep
and training entry points. Do not rely on script default paths; pass
`--config`, `--output-root`, `--checkpoint`, `--manifest`, and `--schema`
explicitly. This code repository provides the scoring contract used after the
model writes canonical predictions.

The released helper
`scripts/reproducibility_helpers/d_sft_train_qwen2vl_lora.py` is the complete
LoRA training entry point for the released auxiliary SFT split. Readers can
train a fresh LoRA if they provide the GPU environment and base model. Exact
checkpoint inference should use the included adapter artifact
`artifacts/d_sft_qwen2vl_lora_checkpoint-final_release_v1.zip` with SHA256
`EA21A19B9813F00DA5D633D4D31FB4C45276EEB56658A5DF076BCA9DF081EC09`.
