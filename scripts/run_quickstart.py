#!/usr/bin/env python3
"""Run a lightweight end-to-end check on an extracted dataset package."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


def run(command: list[str]) -> None:
    print("+ " + " ".join(command))
    subprocess.run(command, cwd=REPO_ROOT, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/quickstart"))
    parser.add_argument("--limit", type=int, default=5, help="Number of test charts to self-score.")
    args = parser.parse_args()

    output_dir = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    run([
        sys.executable,
        "scripts/validators/validate_dataset_mount.py",
        "--root",
        str(args.dataset_root),
        "--validate-target-json",
        "--check-manifest-paths",
        "--output",
        str(output_dir / "dataset_mount_report.json"),
    ])
    run([
        sys.executable,
        "scripts/eval/score_formal300.py",
        "--dataset-root",
        str(args.dataset_root),
        "--predictions",
        str(args.dataset_root / "formal300" / "targets" / "canonical_proxy_gt"),
        "--split",
        "test",
        "--limit",
        str(args.limit),
        "--output-jsonl",
        str(output_dir / "self_score.jsonl"),
        "--summary-json",
        str(output_dir / "self_score_summary.json"),
    ])

    summary = json.loads((output_dir / "self_score_summary.json").read_text(encoding="utf-8"))
    if summary.get("accuracy") != 1.0 or summary.get("missing_predictions") or summary.get("invalid_records"):
        raise RuntimeError(f"Expected exact self-score pass, got: {summary}")
    print(json.dumps({"status": "pass", "output_dir": str(output_dir), "self_score_accuracy": summary["accuracy"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
