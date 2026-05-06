# Anonymous Code Release for NeurIPS 2026 E&D Review

This repository contains the anonymous review code artifact for a benchmark on
extracting canonical missed-approach procedure structure from public FAA
instrument approach chart images.

The dataset archive is hosted separately. This repository intentionally keeps
only lightweight code, schemas, comparison policy files, and reproduction
instructions.

## Contents

- `scripts/data/build_formal300_from_cifp.py`: rebuild canonical targets from
  FAA CIFP plain text and a chart manifest; optionally copy or render chart
  PNGs.
- `scripts/data/create_formal300_split.py`: recreate the score-blind
  airport-grouped 50/200/50 split.
- `scripts/data/create_cross_cycle_pilot_manifest.py`: create a deterministic
  cross-cycle FAA pilot manifest from d-TPP XML plus CIFP.
- `scripts/data/audit_cross_cycle_pilot.py`: summarize pilot composition and
  overlap against formal and auxiliary manifests.
- `scripts/eval/group1_canonical_field_scorer_v2.py`: deterministic
  chart-display-aware field scorer.
- `scripts/validators/validate_canonical_json.py`: JSON Schema validator for
  canonical target or prediction files.
- `scripts/validators/audit_reference_statuses.py`: audit canonical answer
  statuses and fail on `unknown` by default.
- `schemas/missed_approach_leg.schema.json`: canonical output schema.
- `benchmark/formal300/comparison_policy_v2.jsonl`: field comparison policy.

See `REPRODUCE.md` for example commands.

## Hosting Boundary

During review, use two links:

- Dataset link: hosted data archive with Croissant/RAI metadata, dataset card,
  images, PDFs, CIFP records, annotations, and manifests.
- Code link: this repository, containing construction, validation, and scoring
  scripts.

This separation keeps the code artifact small and avoids committing large data
files or hosting-account metadata into git.

## Review Status

No author-identifying information is intentionally included in this anonymous
review artifact. De-anonymized citation metadata can be restored after review.
