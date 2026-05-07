# Script Inventory

This file maps each reviewer-facing task to the script included in this
anonymous code artifact.

| Task | Script or asset |
|---|---|
| Dataset quickstart mount check and self-score | `scripts/run_quickstart.py` |
| Released dataset mount validation | `scripts/validators/validate_dataset_mount.py` |
| CIFP/424 plain text to canonical JSON | `scripts/data/build_formal300_from_cifp.py` |
| FAA PDF page-0 rendering to PNG | `scripts/data/build_formal300_from_cifp.py` |
| formal300 frozen split audit / 50/200/50 split generation | `scripts/data/create_formal300_split.py` |
| Cross-cycle FAA pilot manifest generation | `scripts/data/create_cross_cycle_pilot_manifest.py` |
| Cross-cycle composition and overlap audit | `scripts/data/audit_cross_cycle_pilot.py` |
| Canonical schema validation | `scripts/validators/validate_canonical_json.py` |
| Canonical reference status / unknown audit | `scripts/validators/audit_reference_statuses.py` |
| Chart-display-aware canonical field scoring | `scripts/eval/group1_canonical_field_scorer_v2.py` |
| formal300 batch prediction scoring | `scripts/eval/score_formal300.py` |
| D-SFT helper inference manifest preparation | `scripts/models/prepare_d_sft_inference_manifest.py` |
| Canonical JSON schema | `schemas/missed_approach_leg.schema.json` |
| Field comparison policy | `benchmark/formal300/comparison_policy_v2.jsonl` |
| OCR/model artifact boundary | `docs/model_and_ocr_artifacts.md` |
| Core and observed method environments | `ENVIRONMENTS.md`, `environments/` |

## Packaging Boundary

The dataset and code are intentionally hosted separately during review:

- Dataset host: data archive, Croissant/RAI metadata, dataset card, release
  manifests, images, PDFs, raw CIFP records, annotations, and SFT data.
- Code host: construction, validation, scoring, and reproduction scripts.

This separation keeps the code repository small and makes the double-blind
surface easier to audit.
