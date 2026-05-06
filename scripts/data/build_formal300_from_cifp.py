#!/usr/bin/env python3
"""Build canonical missed-approach targets from FAA CIFP records.

This script is the reviewer-facing extraction of the dataset-construction
logic. It reads an FAA CIFP plain-text file, a chart/procedure manifest, and
materializes per-chart canonical JSON targets plus optional page-0 chart PNGs.

The script does not require access to any author-local repository. Relative
paths in a manifest can be resolved against --dataset-root.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.request import urlretrieve


TERMINATORS = {
    "AF", "CA", "CF", "DF", "FA", "FC", "FD", "FM", "HA", "HF", "HM",
    "IF", "RF", "TF", "VA", "VD", "VI", "VM", "VR",
}
HOLD_TYPES = {"HA", "HF", "HM"}
FIX_APPLICABLE_TYPES = {"CF", "DF", "TF", "AF", "FA", "FC", "FD", "FM", "HA", "HF", "HM", "IF"}
COURSE_CAPABLE_TYPES = {"CA", "CF", "FA", "FC", "FD", "FM", "TF", "VI", "VA", "VD", "VM", "VR"}
MISSED_STARTER_TYPES = {"CA", "VA", "VD", "VI", "VM", "VR"}
FINAL_FIX_LEG_TYPES = {"AF", "CF", "DF", "FA", "FC", "FD", "FM", "TF"}


def read_records(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return []
    if path.suffix.lower() == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    obj = json.loads(text)
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict):
        for key in ("records", "items", "manifest"):
            if isinstance(obj.get(key), list):
                return obj[key]
    raise ValueError(f"Unsupported manifest shape: {path}")


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=False) + "\n")


def clean(value: Any) -> str:
    return str(value or "").strip()


def parse_int(value: Any) -> int | None:
    text = clean(value)
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        return None


def parse_angle(value: Any) -> float | None:
    text = clean(value)
    if not text or not text.isdigit():
        return None
    parsed = int(text) / 10.0
    return int(parsed) if parsed.is_integer() else parsed


def reciprocal(angle: float) -> int | float:
    value = (angle + 180.0) % 360.0
    rounded = round(value, 1)
    return int(rounded) if rounded.is_integer() else rounded


def altitude_desc(raw: Any) -> str:
    code = clean(raw)
    if code == "+":
        return "AT_OR_ABOVE"
    if code == "-":
        return "AT_OR_BELOW"
    if code == "B":
        return "BETWEEN"
    if code == "":
        return "AT"
    return "UNKNOWN"


def answer(status: str, value: Any) -> dict[str, Any]:
    return {"status": status, "value": value}


def compact_number(value: float | None) -> int | float | None:
    if value is None:
        return None
    return int(value) if float(value).is_integer() else value


def normalize_degrees(value: float | None) -> int | float | None:
    if value is None:
        return None
    normalized = float(value) % 360.0
    rounded = round(normalized, 1)
    return int(rounded) if rounded.is_integer() else rounded


def parse_app_record(line: str) -> dict[str, Any] | None:
    line = line.rstrip("\n")
    if not line.startswith("SUSAP") or len(line) < 94:
        return None
    if line[12] != "F":
        return None
    terminator_raw = clean(line[47:50])
    terminator = terminator_raw[:2]
    if terminator not in TERMINATORS:
        return None
    return {
        "airport": clean(line[6:10]),
        "proc_ident": clean(line[13:18]),
        "trans_ident": clean(line[19:25]),
        "seq_no": clean(line[26:29]),
        "fix_ident": clean(line[29:34]),
        "turn_dir": clean(line[43:44]),
        "terminator_raw": terminator_raw,
        "terminator": terminator,
        "recommended_navaid": clean(line[50:54]),
        "theta": parse_angle(line[62:66]),
        "rho_nm": parse_angle(line[66:70]),
        "course_deg": parse_angle(line[70:74]),
        "route_distance_nm": parse_angle(line[74:78]),
        "alt_desc_raw": clean(line[82:83]),
        "altitude1": clean(line[84:89]),
        "altitude2": clean(line[89:94]),
        "raw_record": line,
    }


def load_cifp_index(cifp_file: Path) -> dict[tuple[str, str], list[dict[str, Any]]]:
    by_proc: dict[tuple[str, str], list[dict[str, Any]]] = {}
    with cifp_file.open("r", encoding="latin-1") as handle:
        for line in handle:
            record = parse_app_record(line)
            if record:
                by_proc.setdefault((record["airport"], record["proc_ident"]), []).append(record)
    for records in by_proc.values():
        records.sort(key=lambda item: (item["trans_ident"], int(item["seq_no"] or 0), item["raw_record"]))
    return by_proc


def select_missed_records(
    records: list[dict[str, Any]],
    fallback_ma_count: int | None = None,
    proc_ident: str | None = None,
) -> list[dict[str, Any]]:
    if not records:
        return []

    groups: dict[str, list[dict[str, Any]]] = {}
    for record in records:
        groups.setdefault(record["trans_ident"], []).append(record)
    for group in groups.values():
        group.sort(key=lambda item: int(item["seq_no"] or 0))

    preferred: list[list[dict[str, Any]]] = []
    seen: set[str] = set()
    for trans in ["R", clean(proc_ident)[:1]]:
        if trans and trans in groups and trans not in seen:
            preferred.append(groups[trans])
            seen.add(trans)
    preferred.extend(group for trans, group in sorted(groups.items()) if trans not in seen)

    for group in preferred:
        runway_index = next((idx for idx, record in enumerate(group) if record["fix_ident"].startswith("RW")), None)
        if runway_index is not None:
            missed = group[runway_index + 1 :]
            if missed:
                return missed

        if fallback_ma_count and group:
            return group[-int(fallback_ma_count) :]

        starter_index = next(
            (
                idx for idx, record in enumerate(group[1:], start=1)
                if record["terminator"] in MISSED_STARTER_TYPES
            ),
            None,
        )
        if starter_index is not None:
            return group[starter_index:]

        hold_index = next(
            (idx for idx in range(len(group) - 1, -1, -1) if group[idx]["terminator"] in HOLD_TYPES),
            None,
        )
        if hold_index is not None:
            start = hold_index
            hold_fix = group[hold_index]["fix_ident"]
            while (
                start > 0
                and group[start - 1]["fix_ident"] == hold_fix
                and group[start - 1]["terminator"] in FINAL_FIX_LEG_TYPES
            ):
                start -= 1
            return group[start:]
    return []


def q1_fix_answer(record: dict[str, Any]) -> dict[str, Any]:
    if record["terminator"] not in FIX_APPLICABLE_TYPES:
        return answer("not_applicable", None)
    if record["fix_ident"]:
        return answer("present", record["fix_ident"])
    raise ValueError(f"Missing fix ident for fix-applicable leg: {record['raw_record']}")


def q2_altitude_answer(record: dict[str, Any]) -> dict[str, Any]:
    altitude1 = parse_int(record["altitude1"])
    altitude2 = parse_int(record["altitude2"])
    if altitude1 is None:
        return answer("not_applicable", None)
    desc = altitude_desc(record["alt_desc_raw"])
    return answer("present", {
        "desc": desc,
        "altitude_ft": altitude1,
        "altitude_2_ft": altitude2 if desc == "BETWEEN" else None,
    })


def q3_turn_answer(record: dict[str, Any]) -> dict[str, Any]:
    if record["terminator"] in HOLD_TYPES:
        return answer("not_applicable", None)
    if record["turn_dir"] == "L":
        return answer("present", "LEFT")
    if record["turn_dir"] == "R":
        return answer("present", "RIGHT")
    if record["turn_dir"] == "B":
        return answer("present", "BOTH")
    if record["terminator"] in {"DF", "CF", "RF"}:
        return answer("present", "BOTH")
    return answer("not_applicable", None)


def q4_course_answer(record: dict[str, Any]) -> dict[str, Any]:
    terminator = record["terminator"]
    if terminator in HOLD_TYPES or terminator in {"IF", "DF"}:
        return answer("not_applicable", None)

    navaid = record["recommended_navaid"]
    course = normalize_degrees(record["course_deg"])
    if navaid and course is not None:
        if terminator in {"CF", "FC", "FD"}:
            return answer("present", {
                "type": "navaid_radial",
                "navaid": navaid,
                "radial_deg": reciprocal(course),
                "direction": "inbound",
            })
        if terminator in {"FA", "FM"}:
            return answer("present", {
                "type": "navaid_radial",
                "navaid": navaid,
                "radial_deg": course,
                "direction": "outbound",
            })

    if terminator in COURSE_CAPABLE_TYPES and course is not None:
        return answer("present", {"type": "course_deg", "course_deg": course})
    if terminator in COURSE_CAPABLE_TYPES:
        return answer("not_applicable", None)
    return answer("not_applicable", None)


def q5_hold_answer(record: dict[str, Any]) -> dict[str, Any]:
    if record["terminator"] not in HOLD_TYPES:
        return answer("not_applicable", None)
    raw_leg = clean(record["raw_record"][74:78])
    leg_time = None
    leg_distance = None
    if raw_leg.startswith("T"):
        leg_time_raw = parse_int(raw_leg[1:])
        leg_time = compact_number(leg_time_raw / 10.0) if leg_time_raw is not None else None
    elif raw_leg.isdigit() and parse_int(raw_leg):
        leg_distance = compact_number(parse_int(raw_leg) / 10.0)
    turn = "LEFT" if record["turn_dir"] == "L" else "RIGHT" if record["turn_dir"] == "R" else None
    return answer("present", {
        "inbound_course_deg": normalize_degrees(record["course_deg"]),
        "leg_time_min": leg_time,
        "leg_distance_nm": leg_distance,
        "turn": turn,
    })


def canonical_for_record(record: dict[str, Any], leg_index: int) -> dict[str, Any]:
    return {
        "leg_index": leg_index,
        "answers": {
            "Q_terminator": answer("present", record["terminator"]),
            "Q1_fix_ident": q1_fix_answer(record),
            "Q2_altitude_constraint": q2_altitude_answer(record),
            "Q3_turn": q3_turn_answer(record),
            "Q4_course_or_radial": q4_course_answer(record),
            "Q5_hold_params": q5_hold_answer(record),
        },
    }


def normalize_manifest_row(row: dict[str, Any], index: int) -> dict[str, Any]:
    chart_id = clean(row.get("chart_id") or row.get("id") or row.get("sample_id"))
    airport = clean(row.get("airport") or row.get("icao") or row.get("apt_ident"))
    proc_ident = clean(row.get("proc_ident") or row.get("approach_ident") or row.get("procedure_id"))
    if not chart_id or not airport or not proc_ident:
        raise ValueError(f"Manifest row {index} must define chart_id/id, airport/icao, and proc_ident/approach_ident.")
    pdf_name = clean(row.get("pdf_file") or row.get("pdf_name"))
    if not pdf_name and row.get("pdf_path"):
        pdf_name = Path(clean(row.get("pdf_path"))).name
    image_rel = clean(row.get("image_path") or row.get("image_file"))
    return {
        **row,
        "chart_id": chart_id,
        "airport": airport,
        "proc_ident": proc_ident,
        "pdf_name": pdf_name,
        "image_rel": image_rel,
        "chart_name": clean(row.get("chart_name") or row.get("procedure_name")),
        "split": clean(row.get("final_release_split") or row.get("dataset_split") or row.get("split")),
        "ma_leg_count_hint": parse_int(row.get("ma_leg_count") or row.get("source_ma_leg_count") or row.get("leg_count")),
    }


def official_pdf_url(cycle: str, pdf_name: str) -> str:
    return f"https://aeronav.faa.gov/d-tpp/{cycle}/{pdf_name}" if pdf_name else ""


def resolve_existing_path(path_text: str, dataset_root: Path | None) -> Path | None:
    if not path_text:
        return None
    path = Path(path_text)
    candidates = [path]
    if dataset_root is not None and not path.is_absolute():
        candidates.append(dataset_root / path)
        candidates.append(dataset_root / path.name)
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def ensure_pdf(row: dict[str, Any], pdf_root: Path | None, output_pdf_dir: Path, cycle: str, allow_download: bool) -> Path | None:
    pdf_name = row["pdf_name"]
    if not pdf_name:
        return None
    candidates = []
    if pdf_root is not None:
        candidates.extend([pdf_root / pdf_name, pdf_root / pdf_name.upper(), pdf_root / pdf_name.lower()])
    for candidate in candidates:
        if candidate.exists():
            output_pdf_dir.mkdir(parents=True, exist_ok=True)
            destination = output_pdf_dir / pdf_name
            if candidate.resolve() != destination.resolve():
                shutil.copy2(candidate, destination)
            return destination

    if not allow_download:
        return None
    output_pdf_dir.mkdir(parents=True, exist_ok=True)
    destination = output_pdf_dir / pdf_name
    if destination.exists():
        return destination
    download_url = clean(row.get("pdf_url")) or official_pdf_url(cycle, pdf_name)
    try:
        urlretrieve(download_url, destination)
    except (OSError, URLError):
        if destination.exists():
            destination.unlink()
        return None
    return destination


def render_pdf_first_page(pdf_path: Path, image_path: Path) -> dict[str, int]:
    import fitz

    image_path.parent.mkdir(parents=True, exist_ok=True)
    with fitz.open(pdf_path) as doc:
        page = doc[0]
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
        pix.save(str(image_path))
        return {"width": pix.width, "height": pix.height}


def image_dimensions(path: Path) -> dict[str, int] | None:
    try:
        from PIL import Image

        with Image.open(path) as img:
            return {"width": img.width, "height": img.height}
    except Exception:
        return None


def raw_cifp_text(records: list[dict[str, Any]]) -> str:
    return "\n".join(record["raw_record"] for record in records) + ("\n" if records else "")


def build_dataset(args: argparse.Namespace) -> dict[str, Any]:
    manifest_rows = [normalize_manifest_row(row, idx) for idx, row in enumerate(read_records(args.manifest), start=1)]
    raw_index = load_cifp_index(args.cifp_file)

    output_dir: Path = args.output_dir
    target_dir = output_dir / "targets" / "canonical_proxy_gt"
    raw_dir = output_dir / "targets" / "raw_cifp_per_procedure"
    image_dir = output_dir / "images"
    pdf_dir = output_dir / "pdfs"
    report_rows = []
    combined = []
    warnings = []

    for seq, row in enumerate(manifest_rows, start=1):
        chart_id = row["chart_id"]
        records = raw_index.get((row["airport"], row["proc_ident"]), [])
        missed = select_missed_records(records, row["ma_leg_count_hint"], row["proc_ident"])
        if not missed:
            warnings.append({"chart_id": chart_id, "warning": "no_missed_approach_records_selected"})

        legs = [canonical_for_record(record, idx + 1) for idx, record in enumerate(missed)]
        canonical = {
            "chart_id": chart_id,
            "procedure": {
                "airport": row["airport"],
                "approach_ident": row["proc_ident"],
                "chart_name": row["chart_name"],
            },
            "missed_approach": {
                "leg_count": answer("present", len(legs)),
                "legs": legs,
            },
        }
        write_json(target_dir / f"{chart_id}.json", canonical)
        raw_dir.mkdir(parents=True, exist_ok=True)
        (raw_dir / f"{chart_id}.txt").write_text(raw_cifp_text(records), encoding="latin-1")
        combined.append(canonical)

        image_file = ""
        dims = None
        source_image = resolve_existing_path(row["image_rel"], args.dataset_root)
        if source_image and args.copy_images:
            image_file = f"{seq:03d}__{chart_id}__{source_image.stem}.png"
            image_path = image_dir / image_file
            image_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source_image, image_path)
            dims = image_dimensions(image_path)
        elif not args.no_render:
            pdf_path = ensure_pdf(row, args.pdf_root, pdf_dir, args.cycle, args.allow_download)
            if pdf_path is not None and pdf_path.exists():
                image_file = f"{seq:03d}__{chart_id}__{pdf_path.stem}_p0.png"
                dims = render_pdf_first_page(pdf_path, image_dir / image_file)
            elif row["pdf_name"]:
                warnings.append({"chart_id": chart_id, "warning": f"pdf_unavailable: {row['pdf_name']}"})

        report_rows.append({
            "sample_id": row.get("sample_id") or f"formal300_{seq:03d}",
            "chart_id": chart_id,
            "airport": row["airport"],
            "proc_ident": row["proc_ident"],
            "chart_name": row["chart_name"],
            "split": row["split"],
            "pdf_file": row["pdf_name"],
            "image_file": image_file,
            "reference_json_path": str((target_dir / f"{chart_id}.json").relative_to(output_dir)).replace("\\", "/"),
            "raw_cifp_path": str((raw_dir / f"{chart_id}.txt").relative_to(output_dir)).replace("\\", "/"),
            "leg_count": len(legs),
            "image_dimensions": dims,
        })
        for optional_key in [
            "cycle",
            "state",
            "volume",
            "airport_name",
            "city",
            "procedure_family",
            "procedure_family_key",
            "exact_proc_key",
            "sample_role",
            "pdf_url",
            "source",
            "has_holding",
            "terminator_sequence",
            "raw_cifp_record_count",
        ]:
            if optional_key in row and row.get(optional_key) not in ("", None):
                report_rows[-1][optional_key] = row[optional_key]

    write_jsonl(output_dir / "manifest.jsonl", report_rows)
    write_json(output_dir / "targets" / "canonical_proxy_gt_combined.json", combined)
    report = {
        "input_manifest": str(args.manifest),
        "cifp_file": str(args.cifp_file),
        "output_dir": str(output_dir),
        "records": len(report_rows),
        "warnings": warnings,
    }
    write_json(output_dir / "materialization_report.json", report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True, help="JSON/JSONL chart manifest with chart_id, airport, proc_ident, and optional pdf/image paths.")
    parser.add_argument("--cifp-file", type=Path, required=True, help="FAA CIFP plain-text file, for example FAACIFP18.")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--dataset-root", type=Path, default=None, help="Base directory for relative paths in the manifest.")
    parser.add_argument("--pdf-root", type=Path, default=None, help="Directory containing FAA d-TPP PDFs.")
    parser.add_argument("--cycle", default="2604", help="FAA d-TPP cycle used for optional downloads.")
    parser.add_argument("--allow-download", action="store_true", help="Download missing PDFs from the FAA d-TPP URL pattern.")
    parser.add_argument("--copy-images", action="store_true", help="Copy manifest image_path/image_file when available instead of rendering PDFs.")
    parser.add_argument("--no-render", action="store_true", help="Only write canonical targets and raw CIFP files; do not render chart PNGs.")
    args = parser.parse_args()

    report = build_dataset(args)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
