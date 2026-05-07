# Experiment Entry Points

This repository is the executable scoring and dataset-construction artifact.
It does not contain full model weights, closed-model credentials, raw model
outputs, or GPU training checkpoints. The final review setup should expose
this repository through an anonymous GitHub link. A local code zip may be used
as a supplementary snapshot, but it should not replace the GitHub code link.

## Layer 0: Dataset Sanity Check

Run this after extracting the dataset archive:

```bash
python scripts/run_quickstart.py \
  --dataset-root "$DATASET_ROOT" \
  --output-dir outputs/quickstart
```

The quickstart validates the release layout, checks all formal300 references
against the schema, verifies manifest file links, and self-scores a few test
targets. Self-scoring uses the references as predictions, so it should report
accuracy `1.0`.

## Layer 1: Deterministic Scoring

Any method must emit canonical prediction JSON in the released schema. The
prediction input can be:

- a directory with one `CHART_ID.json` file per chart;
- a JSONL file with one object per line and a `chart_id` field;
- a JSON file containing either one prediction object or a list of objects.

Score the formal test split:

```bash
python scripts/eval/score_formal300.py \
  --dataset-root "$DATASET_ROOT" \
  --predictions path/to/predictions_or_prediction_dir \
  --split test \
  --output-jsonl outputs/formal300_test_scores.jsonl \
  --summary-json outputs/formal300_test_summary.json
```

Missing predictions receive zero correct fields for that chart. Invalid
prediction JSON also receives zero correct fields and is reported in the score
JSONL.

## Layer 2: Dataset Construction Checks

These scripts are for auditing or rebuilding data artifacts, not for model
leaderboard submissions:

With the released dataset only:

```bash
python scripts/data/create_formal300_split.py \
  --release-manifest "$DATASET_ROOT/manifests/formal300_release_manifest.jsonl" \
  --output-dir outputs/split_from_release_manifest
```

```bash
python scripts/data/build_formal300_from_cifp.py \
  --manifest "$DATASET_ROOT/manifests/formal300_release_manifest.jsonl" \
  --dataset-root "$DATASET_ROOT" \
  --cifp-file "$DATASET_ROOT/sources/faa_cifp_2604/FAACIFP18" \
  --output-dir outputs/rebuilt_formal300 \
  --copy-images
```

With pre-release construction inputs:

```bash
python scripts/data/create_formal300_split.py \
  --formal300-dir path/to/formal300_construction_inputs \
  --output-dir outputs/split_50_200_50_seed20260437
```

```bash
python scripts/data/create_cross_cycle_pilot_manifest.py \
  --dtpp-xml path/to/d-TPP_Metafile.xml \
  --cifp-file path/to/FAACIFP18 \
  --output-manifest outputs/ood2603_candidate_manifest.jsonl \
  --summary-json outputs/ood2603_candidate_summary.json \
  --formal-manifest "$DATASET_ROOT/manifests/formal300_release_manifest.jsonl" \
  --auxiliary-manifest "$DATASET_ROOT/manifests/auxiliary_sft_train500_dev100_release_manifest.jsonl"
```

## Layer 3: OCR, Open VLM, and D-SFT Runs

Model-running experiments are method artifacts layered on top of this scoring
contract.

OCR baselines:

- Install the OCR engine separately. OCR-1 used PaddleOCR PP-OCRv5; OCR-2 used
  Tesseract OCR 5.x.
- Convert OCR outputs to canonical JSON predictions.
- Score those predictions with `score_formal300.py`.

Open VLM inference:

- Download the selected open VLM checkpoint from its official registry. The
  D-SFT LoRA run used `Qwen/Qwen2-VL-2B-Instruct`; the model weights are not
  vendored in this repository.
- Run the method's inference wrapper on `formal300/images`.
- Write canonical JSON predictions.
- Score with `score_formal300.py`.

D-SFT / fine-tuning:

- Use the dataset package's auxiliary SFT train/dev files.
- Train with the dataset package helper
  `scripts/reproducibility_helpers/d_sft_train_qwen2vl_lora.py`, or use the
  included LoRA adapter artifact for exact checkpoint inference.
- The checkpoint artifact is
  `artifacts/d_sft_qwen2vl_lora_checkpoint-final_release_v1.zip`, SHA256
  `EA21A19B9813F00DA5D633D4D31FB4C45276EEB56658A5DF076BCA9DF081EC09`.
- Train in a GPU environment and record a model/runtime manifest. The observed
  D-SFT method environment is documented, but this repository does not contain
  a complete original `pip freeze` or `conda env export`.
- Prepare a formal300 inference manifest with
  `scripts/models/prepare_d_sft_inference_manifest.py` before calling the
  dataset-package GPU inference helper.
- Run inference on formal300 images.
- Score with `score_formal300.py`.

See `docs/model_and_ocr_artifacts.md` for the OCR engines, open VLM download
source, D-SFT hyperparameters, and environment boundary.

Closed-model runs:

- Require API credentials and a no-leakage run manifest.
- Frozen raw outputs or a prediction archive are needed for exact reproduction.
- This anonymous repository does not include credentials or raw closed-model
  outputs.
