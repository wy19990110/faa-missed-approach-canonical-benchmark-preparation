# Reproduction Guide

This repository is the anonymous code artifact for the benchmark. The dataset
archive is hosted separately; do not commit the archive or extracted data here.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows PowerShell, activate with:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Dataset Mount

Extract the dataset archive outside the repository or under the ignored
`data/` directory. The examples below assume:

```bash
export DATASET_ROOT=/path/to/NIPS-AIP-Dataset-v1.0-draft
```

PowerShell equivalent:

```powershell
$env:DATASET_ROOT="C:\path\to\NIPS-AIP-Dataset-v1.0-draft"
```

## One-Command Quickstart

Validate the dataset mount and self-score a few formal test references:

```bash
python scripts/run_quickstart.py \
  --dataset-root "$DATASET_ROOT" \
  --output-dir outputs/quickstart
```

PowerShell:

```powershell
python scripts/run_quickstart.py `
  --dataset-root $env:DATASET_ROOT `
  --output-dir outputs/quickstart
```

The self-score path uses released targets as predictions, so the reported
accuracy should be `1.0`. This is a wiring check, not a model result.

## Validate Dataset Mount

```bash
python scripts/validators/validate_dataset_mount.py \
  --root "$DATASET_ROOT" \
  --validate-target-json \
  --check-manifest-paths \
  --output outputs/dataset_mount_report.json
```

Optional full checksum validation can be slow because the release contains
images and PDFs:

```bash
python scripts/validators/validate_dataset_mount.py \
  --root "$DATASET_ROOT" \
  --check-checksums
```

## Validate Canonical JSON

Validate one target:

```bash
python scripts/validators/validate_canonical_json.py \
  --schema schemas/missed_approach_leg.schema.json \
  --input "$DATASET_ROOT/formal300/targets/canonical_proxy_gt/KBLV_R32RY.json"
```

Validate a JSONL file of canonical predictions or targets:

```bash
python scripts/validators/validate_canonical_json.py \
  --schema schemas/missed_approach_leg.schema.json \
  --input predictions.jsonl
```

Validate the released combined JSON array:

```bash
python scripts/validators/validate_canonical_json.py \
  --schema schemas/missed_approach_leg.schema.json \
  --input "$DATASET_ROOT/formal300/targets/canonical_proxy_gt_combined.json"
```

## Score One Prediction

```bash
python scripts/eval/group1_canonical_field_scorer_v2.py \
  --prediction path/to/prediction.json \
  --target "$DATASET_ROOT/formal300/targets/canonical_proxy_gt/KBLV_R32RY.json" \
  --chart-id KBLV_R32RY \
  --output outputs/KBLV_R32RY.score.json
```

The default schema and comparison policy are included in this repository:

- `schemas/missed_approach_leg.schema.json`
- `benchmark/formal300/comparison_policy_v2.jsonl`

## Score a Formal300 Prediction Set

`scripts/eval/score_formal300.py` accepts a directory of `CHART_ID.json`
files, a JSONL file, a JSON list, or a single JSON prediction object. Score the
formal test split with:

```bash
python scripts/eval/score_formal300.py \
  --dataset-root "$DATASET_ROOT" \
  --predictions path/to/predictions_or_prediction_dir \
  --split test \
  --output-jsonl outputs/formal300_test_scores.jsonl \
  --summary-json outputs/formal300_test_summary.json
```

Run a complete self-score of the released test references:

```bash
python scripts/eval/score_formal300.py \
  --dataset-root "$DATASET_ROOT" \
  --predictions "$DATASET_ROOT/formal300/targets/canonical_proxy_gt" \
  --split test \
  --output-jsonl outputs/formal300_test_self_scores.jsonl \
  --summary-json outputs/formal300_test_self_summary.json
```

Missing or invalid predictions receive zero correct fields for the affected
chart and are counted in the summary.

## Experiment Layers

This repository directly runs deterministic validation, scoring, and dataset
construction checks. OCR baselines, open VLM inference, closed-model inference,
and D-SFT training are method-specific layers that must output canonical JSON
predictions before using the scorer. See `docs/experiment_entrypoints.md` and
`ENVIRONMENTS.md`. OCR/model artifact boundaries, download sources, and
observed method environments are summarized in
`docs/model_and_ocr_artifacts.md`.

## D-SFT LoRA Training and Inference

The complete LoRA training entry point is in the dataset package:

```bash
python "$DATASET_ROOT/scripts/reproducibility_helpers/d_sft_train_qwen2vl_lora.py" \
  --config "$DATASET_ROOT/sft/configs/d_sft_training_config.a6000.json" \
  --output-root /path/to/d_sft_training_run \
  --run-id d_sft_train500_dev100
```

Run a smaller wiring check with `--dry-run`. The command requires a GPU model
environment and the Qwen2-VL base model. The observed base model is:

```bash
huggingface-cli download Qwen/Qwen2-VL-2B-Instruct \
  --revision 895c3a49bc3fa70a340399125c650a463535e71c \
  --local-dir /path/to/Qwen2-VL-2B-Instruct
```

If using a local download instead of the Hugging Face cache, copy the dataset
config to an untracked local file and set `model.base_model_id` to that local
directory.

Exact checkpoint inference uses the LoRA adapter artifact included in this
repository:

- `artifacts/d_sft_qwen2vl_lora_checkpoint-final_release_v1.zip`
- SHA256: `EA21A19B9813F00DA5D633D4D31FB4C45276EEB56658A5DF076BCA9DF081EC09`

Prepare the formal300 image manifest:

```bash
python scripts/models/prepare_d_sft_inference_manifest.py \
  --dataset-root "$DATASET_ROOT" \
  --split test \
  --output outputs/d_sft_formal300_test_manifest.jsonl
```

Then run the dataset helper with explicit paths:

```bash
python "$DATASET_ROOT/scripts/reproducibility_helpers/d_sft_infer_qwen2vl_lora.py" \
  --config "$DATASET_ROOT/sft/configs/d_sft_inference_config.a6000.json" \
  --checkpoint /path/to/extracted/d_sft_qwen2vl_lora_checkpoint-final_release_v1 \
  --manifest outputs/d_sft_formal300_test_manifest.jsonl \
  --schema schemas/missed_approach_leg.schema.json \
  --output-root /path/to/d_sft_inference_run \
  --run-id d_sft_formal300_test
```

Score the resulting canonical prediction directory or JSONL with
`scripts/eval/score_formal300.py`.

## Recreate or Audit the 50/200/50 Split

With only the released dataset mounted, republish the frozen split from the
release manifest and write the same audit-style outputs:

```bash
python scripts/data/create_formal300_split.py \
  --release-manifest "$DATASET_ROOT/manifests/formal300_release_manifest.jsonl" \
  --output-dir outputs/split_from_release_manifest
```

Maintainers who also have the pre-release construction inputs can regenerate a
new score-blind candidate from a formal300 construction directory containing
`sample_manifest.jsonl` and `challenge_tags.jsonl`:

```bash
python scripts/data/create_formal300_split.py \
  --formal300-dir path/to/formal300_construction_inputs \
  --output-dir outputs/split_50_200_50_seed20260437
```

The release-facing split names are:

- `core_train`: source split `development`, 50 charts
- `val`: source split `probe`, 50 charts
- `test`: source split `evaluation`, 200 charts

## Rebuild Canonical Targets from CIFP

The dataset archive includes the FAA CIFP cycle file and per-procedure raw
CIFP records. To rebuild canonical targets from a manifest:

```bash
python scripts/data/build_formal300_from_cifp.py \
  --manifest "$DATASET_ROOT/manifests/formal300_release_manifest.jsonl" \
  --dataset-root "$DATASET_ROOT" \
  --cifp-file "$DATASET_ROOT/sources/faa_cifp_2604/FAACIFP18" \
  --output-dir outputs/rebuilt_formal300 \
  --copy-images
```

To render PNGs from source PDFs instead of copying release images, provide a
PDF root and omit `--copy-images`:

```bash
python scripts/data/build_formal300_from_cifp.py \
  --manifest "$DATASET_ROOT/manifests/formal300_release_manifest.jsonl" \
  --dataset-root "$DATASET_ROOT" \
  --cifp-file "$DATASET_ROOT/sources/faa_cifp_2604/FAACIFP18" \
  --pdf-root "$DATASET_ROOT/formal300/pdfs" \
  --output-dir outputs/rebuilt_formal300
```

Generated files are written under `outputs/`, which is ignored by git.

## Build a Cross-Cycle FAA Pilot Set

The cross-cycle pilot uses another FAA d-TPP/CIFP cycle and is intended only as
a small stress audit, not as a formal leaderboard split. The example below uses
cycle `2603`.

```bash
python scripts/data/create_cross_cycle_pilot_manifest.py \
  --dtpp-xml path/to/d-TPP_Metafile.xml \
  --cifp-file path/to/FAACIFP18 \
  --output-manifest outputs/ood2603_candidate_manifest.jsonl \
  --summary-json outputs/ood2603_candidate_summary.json \
  --formal-manifest "$DATASET_ROOT/manifests/formal300_release_manifest.jsonl" \
  --auxiliary-manifest "$DATASET_ROOT/manifests/auxiliary_sft_train500_dev100_release_manifest.jsonl" \
  --cycle 2603 \
  --avoid-scope formal_aux_all
```

Materialize the selected charts:

```bash
python scripts/data/build_formal300_from_cifp.py \
  --manifest outputs/ood2603_candidate_manifest.jsonl \
  --cifp-file path/to/FAACIFP18 \
  --output-dir outputs/ood_cross_cycle_pilot_2603 \
  --cycle 2603 \
  --allow-download
```

Validate and audit the result:

```bash
python scripts/validators/validate_canonical_json.py \
  --schema schemas/missed_approach_leg.schema.json \
  --input outputs/ood_cross_cycle_pilot_2603/targets/canonical_proxy_gt_combined.json

python scripts/validators/audit_reference_statuses.py \
  --input outputs/ood_cross_cycle_pilot_2603/targets/canonical_proxy_gt \
  --output outputs/ood_cross_cycle_pilot_2603/metadata/reference_status_audit.json

python scripts/data/audit_cross_cycle_pilot.py \
  --pilot-manifest outputs/ood_cross_cycle_pilot_2603/manifest.jsonl \
  --formal-manifest "$DATASET_ROOT/manifests/formal300_release_manifest.jsonl" \
  --auxiliary-manifest "$DATASET_ROOT/manifests/auxiliary_sft_train500_dev100_release_manifest.jsonl" \
  --output outputs/ood_cross_cycle_pilot_2603/metadata/overlap_distribution_report.json
```
