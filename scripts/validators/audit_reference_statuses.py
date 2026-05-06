#!/usr/bin/env python3
"""Audit canonical reference answer statuses.

By default this treats any `unknown` status as a failure, matching the corrected
evaluation contract used by the released references.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any


def load_docs(path: Path) -> list[tuple[Path, dict[str, Any]]]:
    files = sorted(path.rglob("*.json")) if path.is_dir() else [path]
    docs: list[tuple[Path, dict[str, Any]]] = []
    for file_path in files:
        obj = json.loads(file_path.read_text(encoding="utf-8"))
        if isinstance(obj, list):
            docs.extend((file_path, item) for item in obj)
        else:
            docs.append((file_path, obj))
    return docs


def audit(path: Path) -> dict[str, Any]:
    status_counts: Counter[str] = Counter()
    field_status_counts: Counter[str] = Counter()
    unknowns: list[dict[str, Any]] = []
    docs = load_docs(path)

    for file_path, doc in docs:
        for leg in doc.get("missed_approach", {}).get("legs", []):
            answers = leg.get("answers", {})
            terminator = answers.get("Q_terminator", {}).get("value")
            for field, answer in answers.items():
                if not isinstance(answer, dict) or "status" not in answer:
                    continue
                status = answer["status"]
                status_counts[status] += 1
                field_status_counts[f"{field}|{status}"] += 1
                if status == "unknown":
                    unknowns.append({
                        "file": str(file_path),
                        "chart_id": doc.get("chart_id"),
                        "leg_index": leg.get("leg_index"),
                        "terminator": terminator,
                        "field": field,
                    })

    return {
        "input": str(path),
        "document_count": len(docs),
        "status_counts": dict(status_counts),
        "field_status_counts": dict(field_status_counts),
        "unknown_count": len(unknowns),
        "unknowns": unknowns,
        "pass": len(unknowns) == 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--allow-unknown", action="store_true")
    args = parser.parse_args()

    report = audit(args.input)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["unknown_count"] and not args.allow_unknown:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
