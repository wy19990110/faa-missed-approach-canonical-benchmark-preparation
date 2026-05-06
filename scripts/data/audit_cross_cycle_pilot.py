#!/usr/bin/env python3
"""Summarize overlap and composition for a cross-cycle pilot manifest."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any


def clean(value: Any) -> str:
    return str(value or "").strip()


def read_jsonl(path: Path | None) -> list[dict[str, Any]]:
    if path is None or not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def key_sets(rows: list[dict[str, Any]]) -> dict[str, set[str]]:
    return {
        "airports": {clean(row.get("airport")) for row in rows if clean(row.get("airport"))},
        "exact_proc_keys": {
            clean(row.get("exact_proc_key")) or f"{clean(row.get('airport'))}|{clean(row.get('proc_ident'))}"
            for row in rows
            if clean(row.get("airport")) and clean(row.get("proc_ident"))
        },
        "family_keys": {
            clean(row.get("procedure_family_key") or row.get("family_key"))
            for row in rows
            if clean(row.get("procedure_family_key") or row.get("family_key"))
        },
        "chart_ids": {clean(row.get("chart_id")) for row in rows if clean(row.get("chart_id"))},
        "pdf_names": {
            Path(clean(row.get("pdf_file") or row.get("pdf_name") or row.get("pdf_path"))).name.upper()
            for row in rows
            if clean(row.get("pdf_file") or row.get("pdf_name") or row.get("pdf_path"))
        },
    }


def sorted_overlap(left: set[str], right: set[str]) -> list[str]:
    return sorted(item for item in left & right if item)


def audit(pilot_rows: list[dict[str, Any]], formal_rows: list[dict[str, Any]], auxiliary_rows: list[dict[str, Any]]) -> dict[str, Any]:
    pilot = key_sets(pilot_rows)
    formal = key_sets(formal_rows)
    formal_test = key_sets([row for row in formal_rows if row.get("final_release_split") == "test"])
    auxiliary = key_sets(auxiliary_rows)

    leg_counts = Counter(str(row.get("leg_count")) for row in pilot_rows)
    families = Counter(clean(row.get("procedure_family")) for row in pilot_rows)
    holding = Counter("holding" if row.get("has_holding") else "non_holding" for row in pilot_rows)
    rnav = Counter("RNAV" if clean(row.get("procedure_family")).startswith("RNAV") else "non_RNAV" for row in pilot_rows)
    three_leg = Counter("3_leg" if int(row.get("leg_count") or 0) == 3 else "non_3_leg" for row in pilot_rows)

    return {
        "sample_count": len(pilot_rows),
        "airport_count": len(pilot["airports"]),
        "distribution": {
            "procedure_family": dict(families),
            "rnav_vs_non_rnav": dict(rnav),
            "leg_count": dict(leg_counts),
            "three_leg_vs_non_three_leg": dict(three_leg),
            "holding_vs_non_holding": dict(holding),
        },
        "overlap": {
            "formal_test_airports": sorted_overlap(pilot["airports"], formal_test["airports"]),
            "formal_all_airports": sorted_overlap(pilot["airports"], formal["airports"]),
            "auxiliary_airports": sorted_overlap(pilot["airports"], auxiliary["airports"]),
            "formal_test_exact_proc_keys": sorted_overlap(pilot["exact_proc_keys"], formal_test["exact_proc_keys"]),
            "formal_all_exact_proc_keys": sorted_overlap(pilot["exact_proc_keys"], formal["exact_proc_keys"]),
            "auxiliary_exact_proc_keys": sorted_overlap(pilot["exact_proc_keys"], auxiliary["exact_proc_keys"]),
            "formal_all_chart_ids": sorted_overlap(pilot["chart_ids"], formal["chart_ids"]),
            "auxiliary_chart_ids": sorted_overlap(pilot["chart_ids"], auxiliary["chart_ids"]),
            "formal_all_pdf_names": sorted_overlap(pilot["pdf_names"], formal["pdf_names"]),
            "auxiliary_pdf_names": sorted_overlap(pilot["pdf_names"], auxiliary["pdf_names"]),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot-manifest", type=Path, required=True)
    parser.add_argument("--formal-manifest", type=Path, default=None)
    parser.add_argument("--auxiliary-manifest", type=Path, default=None)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    report = audit(
        read_jsonl(args.pilot_manifest),
        read_jsonl(args.formal_manifest),
        read_jsonl(args.auxiliary_manifest),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
