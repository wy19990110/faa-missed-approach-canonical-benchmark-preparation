# Dataset and Code Hosting Boundary

For anonymous review, the dataset and code artifacts are handled as separate
review surfaces.

## Dataset Archive

The dataset host should contain:

- Croissant and Responsible AI metadata;
- dataset card, ethics statement, citation metadata, and license;
- release manifests and checksums;
- chart PNGs and source PDFs;
- raw CIFP plain text and per-procedure CIFP records;
- canonical target JSON files;
- visual annotations and annotation inventories;
- auxiliary SFT data and prompts.

The dataset archive is not committed to this code repository.

## Code Repository

The code host should contain:

- target construction and materialization scripts;
- split-generation scripts;
- canonical schema and validation helpers;
- scorer and comparison policy files;
- reproduction documentation;
- the small optional D-SFT LoRA adapter artifact used for exact checkpoint
  inference;
- small examples if needed.

The code repository should not contain dataset archives, server exports, local
paths, hosting-account metadata, personal names, or private service tokens.

## Why Separate Them

The split makes review simpler: reviewers can cite and inspect the code without
downloading the full data archive, while the dataset host remains the source of
record for data files, checksums, Croissant metadata, and long-term preservation.
The LoRA adapter is kept in the code repository only because it is a small
method artifact and avoids a third hosting surface.
