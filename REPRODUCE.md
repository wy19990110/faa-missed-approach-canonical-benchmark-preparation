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

## Recreate the 50/200/50 Split

The split generator expects a formal300 construction directory containing
`sample_manifest.jsonl` and `challenge_tags.jsonl` from the pre-release
construction stage:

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
