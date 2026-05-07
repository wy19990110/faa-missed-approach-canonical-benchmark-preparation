# Anonymous Code Release for NeurIPS 2026 E&D Review

This repository contains the anonymous review code artifact for a benchmark on
extracting canonical missed-approach procedure structure from public FAA
instrument approach chart images.

The dataset archive is hosted separately. This repository keeps code, schemas,
comparison policy files, reproduction instructions, and one small optional
D-SFT LoRA adapter artifact.

## Contents

- `scripts/run_quickstart.py`: end-to-end smoke check for an extracted dataset
  package; validates the mount and self-scores a few released targets.
- `scripts/data/build_formal300_from_cifp.py`: rebuild canonical targets from
  FAA CIFP plain text and a chart manifest; optionally copy or render chart
  PNGs.
- `scripts/data/create_formal300_split.py`: audit the released frozen split or
  recreate a score-blind airport-grouped 50/200/50 split from construction
  inputs.
- `scripts/data/create_cross_cycle_pilot_manifest.py`: create a deterministic
  cross-cycle FAA pilot manifest from d-TPP XML plus CIFP.
- `scripts/data/audit_cross_cycle_pilot.py`: summarize pilot composition and
  overlap against formal and auxiliary manifests.
- `scripts/eval/group1_canonical_field_scorer_v2.py`: deterministic
  chart-display-aware field scorer.
- `scripts/eval/score_formal300.py`: batch scorer for formal300 prediction
  directories, JSONL files, JSON lists, or single prediction JSON files.
- `scripts/models/prepare_d_sft_inference_manifest.py`: convert the release
  manifest into the absolute-path manifest expected by the D-SFT GPU helper
  scripts in the dataset package.
- `scripts/validators/validate_dataset_mount.py`: validate that the extracted
  dataset package matches the release layout expected by this code artifact.
- `scripts/validators/validate_canonical_json.py`: JSON Schema validator for
  canonical target or prediction files; supports JSONL, single JSON objects,
  and JSON arrays.
- `scripts/validators/audit_reference_statuses.py`: audit canonical answer
  statuses and fail on `unknown` by default.
- `schemas/missed_approach_leg.schema.json`: canonical output schema.
- `benchmark/formal300/comparison_policy_v2.jsonl`: field comparison policy.
- `artifacts/d_sft_qwen2vl_lora_checkpoint-final_release_v1.zip`: optional
  D-SFT LoRA adapter checkpoint for exact checkpoint inference.

See `REPRODUCE.md` for runnable commands, `docs/experiment_entrypoints.md` for
experiment layers, `ENVIRONMENTS.md` for environment boundaries, and
`docs/model_and_ocr_artifacts.md` for OCR/model artifact boundaries.

## Quickstart

After extracting the dataset archive:

```bash
export DATASET_ROOT=/path/to/NIPS-AIP-Dataset-v1.0-draft
python -m pip install -r requirements.txt
python scripts/run_quickstart.py --dataset-root "$DATASET_ROOT"
```

PowerShell:

```powershell
$env:DATASET_ROOT="C:\path\to\NIPS-AIP-Dataset-v1.0-draft"
python -m pip install -r requirements.txt
python scripts/run_quickstart.py --dataset-root $env:DATASET_ROOT
```

To score model predictions:

```bash
python scripts/eval/score_formal300.py \
  --dataset-root "$DATASET_ROOT" \
  --predictions path/to/predictions_or_prediction_dir \
  --split test
```

## Hosting Boundary

During review, use an anonymous GitHub repository link for this code artifact.
The local zip built from this directory is only a clean audit/supplementary
snapshot and is not a replacement for the anonymous GitHub link.

Use two main links:

- Dataset link: hosted data archive with Croissant/RAI metadata, dataset card,
  images, PDFs, CIFP records, annotations, and manifests.
- Code link: this repository, containing construction, validation, and scoring
  scripts plus the small optional LoRA adapter artifact.

- `d_sft_qwen2vl_lora_checkpoint-final_release_v1.zip`
- SHA256: `EA21A19B9813F00DA5D633D4D31FB4C45276EEB56658A5DF076BCA9DF081EC09`

This separation keeps the full dataset out of git while avoiding a separate
upload step for the small LoRA adapter.

## Review Status

No author-identifying information is intentionally included in this anonymous
review artifact. De-anonymized citation metadata can be restored after review.
