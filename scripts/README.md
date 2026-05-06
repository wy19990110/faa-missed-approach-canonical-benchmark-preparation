# Scripts

Review-safe scripts are grouped by task:

- `data/`: dataset construction, CIFP projection, rendering, split creation,
  and cross-cycle pilot manifest audits.
- `eval/`: canonical field scoring.
- `validators/`: schema, format, and reference-status validation.

The scripts expect the dataset archive to be mounted separately. They do not
contain account names, server addresses, local machine paths, or model-provider
credentials.
