#!/usr/bin/env python3
"""Prepare a D-SFT inference manifest from the released formal300 manifest."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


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


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=False) + "\n")


def build_manifest(args: argparse.Namespace) -> dict[str, Any]:
    dataset_root: Path = args.dataset_root.resolve()
    manifest_path = args.manifest or (dataset_root / "manifests" / "formal300_release_manifest.jsonl")
    rows = read_jsonl(manifest_path)
    if args.split != "all":
        rows = [row for row in rows if row.get("final_release_split") == args.split]
    rows = sorted(rows, key=lambda row: str(row.get("sample_id") or row.get("chart_id")))
    if args.limit is not None:
        rows = rows[: args.limit]

    output_rows: list[dict[str, Any]] = []
    missing: list[str] = []
    for row in rows:
        image_rel = row.get("image_path")
        target_rel = row.get("reference_json_path")
        if not image_rel or not target_rel:
            raise ValueError(f"Manifest row missing image_path or reference_json_path: {row.get('chart_id')}")
        image_path = dataset_root / str(image_rel)
        target_path = dataset_root / str(target_rel)
        if not image_path.exists():
            missing.append(str(image_path))
        if not target_path.exists():
            missing.append(str(target_path))
        output_rows.append(
            {
                "sample_id": row.get("sample_id"),
                "chart_id": row["chart_id"],
                "split": row.get("final_release_split"),
                "image_path": str(image_path.resolve()),
                "target_path": str(target_path.resolve()),
                "canonical_proxy_gt_file": str(target_path.resolve()),
                "pdf_path": str((dataset_root / str(row.get("pdf_path", ""))).resolve()) if row.get("pdf_path") else None,
                "source_manifest": str(manifest_path.resolve()),
            }
        )

    if missing and not args.allow_missing:
        preview = "\n".join(missing[:10])
        raise FileNotFoundError(f"Missing referenced files ({len(missing)} total):\n{preview}")

    write_jsonl(args.output, output_rows)
    return {
        "dataset_root": str(dataset_root),
        "source_manifest": str(manifest_path.resolve()),
        "split": args.split,
        "rows": len(output_rows),
        "missing_referenced_files": len(missing),
        "output": str(args.output),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--split", choices=["all", "core_train", "val", "test"], default="test")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--output", type=Path, default=Path("outputs/d_sft_formal300_test_manifest.jsonl"))
    parser.add_argument("--allow-missing", action="store_true")
    args = parser.parse_args()

    summary = build_manifest(args)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
