#!/usr/bin/env python3
"""Validate the released dataset package layout used by this code artifact."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCHEMA = REPO_ROOT / "schemas" / "missed_approach_leg.schema.json"

REQUIRED_PATHS = [
    "README.md",
    "DATASET_CARD.md",
    "LICENSE",
    "checksums.sha256",
    "croissant.json",
    "manifests/formal300_release_manifest.jsonl",
    "manifests/auxiliary_sft_train500_dev100_release_manifest.jsonl",
    "manifests/splits.json",
    "formal300/images",
    "formal300/pdfs",
    "formal300/targets/canonical_proxy_gt",
    "formal300/targets/canonical_proxy_gt_combined.json",
    "formal300/targets/raw_cifp_per_procedure",
    "sources/faa_cifp_2604/FAACIFP18",
    "schemas/missed_approach_leg.schema.json",
]


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            if not isinstance(obj, dict):
                raise ValueError(f"{path}:{line_no}: expected JSON object")
            rows.append(obj)
    return rows


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_checksums(root: Path, limit: int | None = None) -> tuple[int, list[str]]:
    checksum_path = root / "checksums.sha256"
    checked = 0
    failures: list[str] = []
    with checksum_path.open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                expected, rel_path = line.split(None, 1)
            except ValueError:
                failures.append(f"checksums.sha256:{line_no}: malformed line")
                continue
            rel_path = rel_path.strip()
            path = root / rel_path
            if not path.exists():
                failures.append(f"checksums.sha256:{line_no}: missing listed file {rel_path}")
                continue
            actual = sha256(path)
            checked += 1
            if actual != expected:
                failures.append(f"checksums.sha256:{line_no}: checksum mismatch for {rel_path}")
            if limit is not None and checked >= limit:
                break
    return checked, failures


def validate_targets(root: Path, schema_path: Path) -> tuple[int, list[str]]:
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    target_dir = root / "formal300" / "targets" / "canonical_proxy_gt"
    checked = 0
    failures: list[str] = []
    for path in sorted(target_dir.glob("*.json")):
        checked += 1
        obj = json.loads(path.read_text(encoding="utf-8"))
        for error in sorted(validator.iter_errors(obj), key=lambda err: list(err.path)):
            loc = ".".join(str(part) for part in error.path) or "<root>"
            failures.append(f"{path.relative_to(root).as_posix()}:{loc}: {error.message}")
    return checked, failures


def validate_manifest_file_links(root: Path, manifest_rows: list[dict[str, Any]]) -> list[str]:
    failures: list[str] = []
    path_fields = [
        "image_path",
        "pdf_path",
        "reference_json_path",
        "raw_cifp_path",
    ]
    for index, row in enumerate(manifest_rows, start=1):
        chart_id = row.get("chart_id") or f"row_{index}"
        for field in path_fields:
            value = row.get(field)
            if not value:
                failures.append(f"manifest row {index} ({chart_id}): missing {field}")
                continue
            if not (root / str(value)).exists():
                failures.append(f"manifest row {index} ({chart_id}): {field} does not exist: {value}")
    return failures


def validate_dataset(
    root: Path,
    *,
    schema_path: Path = DEFAULT_SCHEMA,
    validate_target_json: bool = False,
    check_manifest_paths: bool = False,
    check_checksums: bool = False,
    checksum_limit: int | None = None,
) -> dict[str, Any]:
    root = root.resolve()
    missing_required = [rel for rel in REQUIRED_PATHS if not (root / rel).exists()]

    formal_manifest = root / "manifests" / "formal300_release_manifest.jsonl"
    manifest_rows = read_jsonl(formal_manifest) if formal_manifest.exists() else []
    pdf_files = {
        path.resolve()
        for pattern in ("*.PDF", "*.pdf")
        for path in (root / "formal300" / "pdfs").glob(pattern)
    }

    counts = {
        "formal_manifest_rows": len(manifest_rows),
        "formal_images": len(list((root / "formal300" / "images").glob("*.png"))),
        "formal_pdfs": len(pdf_files),
        "formal_reference_json": len(list((root / "formal300" / "targets" / "canonical_proxy_gt").glob("*.json"))),
        "formal_raw_cifp": len(list((root / "formal300" / "targets" / "raw_cifp_per_procedure").glob("*.txt"))),
    }
    count_failures = [
        f"{key}: expected 300, found {value}"
        for key, value in counts.items()
        if key.startswith("formal_") and value != 300
    ]

    manifest_path_failures = validate_manifest_file_links(root, manifest_rows) if check_manifest_paths else []

    target_checked = 0
    target_failures: list[str] = []
    if validate_target_json:
        target_checked, target_failures = validate_targets(root, schema_path)

    checksum_checked = 0
    checksum_failures: list[str] = []
    if check_checksums and (root / "checksums.sha256").exists():
        checksum_checked, checksum_failures = validate_checksums(root, checksum_limit)

    failures = missing_required + count_failures + manifest_path_failures + target_failures + checksum_failures
    return {
        "dataset_root": str(root),
        "status": "pass" if not failures else "fail",
        "missing_required_paths": missing_required,
        "counts": counts,
        "count_failures": count_failures,
        "manifest_path_failures": manifest_path_failures,
        "target_json_checked": target_checked,
        "target_json_failures": target_failures,
        "checksum_checked": checksum_checked,
        "checksum_failures": checksum_failures,
        "failure_count": len(failures),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Extracted dataset root directory.")
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA)
    parser.add_argument("--validate-target-json", action="store_true")
    parser.add_argument("--check-manifest-paths", action="store_true")
    parser.add_argument("--check-checksums", action="store_true")
    parser.add_argument("--checksum-limit", type=int, default=None, help="Optional quick checksum limit.")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    report = validate_dataset(
        args.root,
        schema_path=args.schema,
        validate_target_json=args.validate_target_json,
        check_manifest_paths=args.check_manifest_paths,
        check_checksums=args.check_checksums,
        checksum_limit=args.checksum_limit,
    )
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
