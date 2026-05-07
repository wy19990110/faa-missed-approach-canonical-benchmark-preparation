#!/usr/bin/env python3
"""Batch-score formal300 canonical predictions against the released dataset."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from group1_canonical_field_scorer_v2 import (
    DEFAULT_POLICY_PATH,
    DEFAULT_SCHEMA_PATH,
    QUESTION_FIELDS,
    load_json,
    load_policy,
    score_canonical,
    validate_canonical,
    write_json,
)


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


def read_records(path: Path) -> list[dict[str, Any]]:
    if path.suffix.lower() == ".jsonl":
        return read_jsonl(path)
    obj = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(obj, list):
        return [item for item in obj if isinstance(item, dict)]
    if isinstance(obj, dict):
        return [obj]
    raise ValueError(f"Unsupported prediction file shape: {path}")


def load_predictions(path: Path) -> dict[str, dict[str, Any]]:
    if path.is_dir():
        predictions: dict[str, dict[str, Any]] = {}
        for file_path in sorted(path.glob("*.json")):
            obj = json.loads(file_path.read_text(encoding="utf-8"))
            if not isinstance(obj, dict):
                continue
            chart_id = obj.get("chart_id") or file_path.stem
            if isinstance(chart_id, str):
                predictions[chart_id] = obj
        return predictions

    predictions = {}
    for obj in read_records(path):
        chart_id = obj.get("chart_id")
        if not isinstance(chart_id, str):
            raise ValueError(f"{path}: prediction record is missing string chart_id")
        predictions[chart_id] = obj
    return predictions


def target_field_count(target: dict[str, Any]) -> int:
    legs = target.get("missed_approach", {}).get("legs", [])
    return 1 + len(legs) * len(QUESTION_FIELDS)


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=False) + "\n")


def select_manifest_rows(rows: list[dict[str, Any]], split: str, limit: int | None) -> list[dict[str, Any]]:
    if split != "all":
        rows = [row for row in rows if row.get("final_release_split") == split]
    rows = sorted(rows, key=lambda row: str(row.get("sample_id") or row.get("chart_id")))
    if limit is not None:
        rows = rows[:limit]
    return rows


def score_dataset(args: argparse.Namespace) -> dict[str, Any]:
    dataset_root: Path = args.dataset_root
    manifest_path = args.manifest or (dataset_root / "manifests" / "formal300_release_manifest.jsonl")
    manifest_rows = select_manifest_rows(read_jsonl(manifest_path), args.split, args.limit)
    predictions = load_predictions(args.predictions)
    schema = load_json(args.schema)
    validator = Draft202012Validator(schema)
    policies = load_policy(args.policy)

    rows: list[dict[str, Any]] = []
    correct_total = 0
    field_total = 0
    missing_count = 0
    invalid_count = 0
    scored_count = 0

    for item in manifest_rows:
        chart_id = item["chart_id"]
        target_path = dataset_root / item["reference_json_path"]
        target = load_json(target_path)
        target_errors = validate_canonical(target, validator)
        total = target_field_count(target)
        pred = predictions.get(chart_id)
        detail: dict[str, Any] = {
            "chart_id": chart_id,
            "sample_id": item.get("sample_id"),
            "split": item.get("final_release_split"),
            "target_path": str(target_path),
            "correct": 0,
            "total": total,
            "accuracy": 0.0 if total else None,
            "prediction_status": "missing",
            "prediction_validation_errors": [],
            "target_validation_errors": target_errors,
        }

        if target_errors:
            detail["prediction_status"] = "target_invalid"
            invalid_count += 1
        elif pred is None:
            missing_count += 1
        else:
            pred_errors = validate_canonical(pred, validator)
            detail["prediction_validation_errors"] = pred_errors
            if pred_errors:
                detail["prediction_status"] = "prediction_invalid"
                invalid_count += 1
            else:
                score = score_canonical(pred, target, chart_id=chart_id, policies=policies)
                detail.update({
                    "correct": score["correct"],
                    "total": score["total"],
                    "accuracy": score["accuracy"],
                    "prediction_status": "scored",
                })
                scored_count += 1
                if args.detail_dir:
                    write_json(args.detail_dir / f"{chart_id}.score.json", {
                        "chart_id": chart_id,
                        "prediction_status": "scored",
                        "score": score,
                    })

        rows.append(detail)
        correct_total += int(detail["correct"] or 0)
        field_total += int(detail["total"] or 0)

    write_jsonl(args.output_jsonl, rows)
    summary = {
        "dataset_root": str(dataset_root),
        "manifest": str(manifest_path),
        "predictions": str(args.predictions),
        "schema": str(args.schema),
        "policy": str(args.policy),
        "split": args.split,
        "charts_requested": len(manifest_rows),
        "charts_scored": scored_count,
        "missing_predictions": missing_count,
        "invalid_records": invalid_count,
        "correct": correct_total,
        "total": field_total,
        "accuracy": correct_total / field_total if field_total else None,
        "output_jsonl": str(args.output_jsonl),
    }
    write_json(args.summary_json, summary)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--predictions", type=Path, required=True, help="Directory of CHART_ID.json files, JSONL, JSON list, or one JSON object.")
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--split", choices=["all", "core_train", "val", "test"], default="test")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA_PATH)
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY_PATH)
    parser.add_argument("--output-jsonl", type=Path, default=Path("outputs/formal300_scores.jsonl"))
    parser.add_argument("--summary-json", type=Path, default=Path("outputs/formal300_score_summary.json"))
    parser.add_argument("--detail-dir", type=Path, default=None)
    args = parser.parse_args()

    summary = score_dataset(args)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary["invalid_records"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
