# Scripts

Review-safe scripts are grouped by task:

- `run_quickstart.py`: cross-platform dataset mount and self-score check.
- `data/`: dataset construction, CIFP projection, rendering, split creation,
  and cross-cycle pilot manifest audits.
- `eval/`: single-chart and batch canonical field scoring.
- `models/`: lightweight helpers for model-running artifacts that live outside
  the CPU scoring environment.
- `validators/`: dataset mount, schema, format, and reference-status validation.

The scripts expect the dataset archive to be mounted separately. They do not
contain account names, server addresses, local machine paths, or model-provider
credentials.
