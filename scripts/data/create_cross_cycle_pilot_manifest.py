#!/usr/bin/env python3
"""Create a small FAA cross-cycle pilot manifest from d-TPP XML and CIFP.

The output is a deterministic, reviewer-facing manifest for a lightweight
cross-cycle stress audit. It intentionally keeps to simple procedure-name
patterns whose chart names map unambiguously to CIFP procedure identifiers.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any

from build_formal300_from_cifp import load_cifp_index, select_missed_records


DEFAULT_QUOTAS = {
    "RNAV_RWY": 10,
    "RNAV_CIRCLING": 4,
    "ILS_OR_LOC": 8,
    "LOC": 4,
    "ILS": 2,
    "VOR": 2,
}


def clean(value: Any) -> str:
    return str(value or "").strip()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if path is None or not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=False) + "\n")


def normalized_runway(chart_name: str) -> str | None:
    match = re.search(r"\bRWY\s+(\d{1,2})([LRC]?)\b", chart_name.upper())
    if not match:
        return None
    return f"{int(match.group(1)):02d}{match.group(2).upper()}"


def chart_suffix(chart_name: str) -> str | None:
    name = chart_name.upper().strip()
    match = re.search(r"\bRNAV \([^)]+\)\s+([YZWV])\s+RWY\b", name)
    if match:
        return match.group(1)
    match = re.search(r"\b(?:ILS|LOC|VOR|NDB)(?:/DME)?\s+([YZWV])\s+RWY\b", name)
    if match:
        return match.group(1)
    match = re.search(r"\b([YZWV])\s+OR\s+LOC\b", name)
    if match:
        return match.group(1)
    return None


def derive_simple_procedure_candidates(chart_name: str) -> list[tuple[str, str]]:
    name = chart_name.upper().strip()
    runway = normalized_runway(name)
    suffix = chart_suffix(name)
    output: list[tuple[str, str]] = []

    if runway and re.fullmatch(r"RNAV \(GPS\)(?:\s+[YZWV])?\s+RWY\s+\d{1,2}[LRC]?", name):
        output.append(("RNAV_RWY", f"R{runway}" + (f"-{suffix}" if suffix else "")))
        if suffix:
            output.append(("RNAV_RWY", f"R{runway}{suffix}"))

    if runway and re.fullmatch(r"RNAV \(RNP\)(?:\s+[YZWV])?\s+RWY\s+\d{1,2}[LRC]?", name):
        output.append(("RNP_RWY", f"R{runway}" + (f"-{suffix}" if suffix else "")))
        if suffix:
            output.append(("RNP_RWY", f"R{runway}{suffix}"))

    circling = re.fullmatch(r"RNAV \(GPS\)-([A-Z])", name)
    if circling:
        output.append(("RNAV_CIRCLING", f"RNV-{circling.group(1)}"))

    circling_rnp = re.fullmatch(r"RNAV \(RNP\)-([A-Z])", name)
    if circling_rnp:
        output.append(("RNP_CIRCLING", f"RNV-{circling_rnp.group(1)}"))

    if runway and "ILS" in name and "LOC" in name:
        output.append(("ILS_OR_LOC", f"I{runway}" + (f"-{suffix}" if suffix else "")))
        if suffix:
            output.append(("ILS_OR_LOC", f"I{runway}{suffix}"))

    if runway and re.fullmatch(r"ILS(?:\s+[YZWV])?\s+RWY\s+\d{1,2}[LRC]?", name):
        output.append(("ILS", f"I{runway}" + (f"-{suffix}" if suffix else "")))
        if suffix:
            output.append(("ILS", f"I{runway}{suffix}"))

    if runway and re.fullmatch(r"LOC(?:/DME)?(?:\s+[YZWV])?\s+RWY\s+\d{1,2}[LRC]?", name):
        output.append(("LOC", f"L{runway}" + (f"-{suffix}" if suffix else "")))
        if suffix:
            output.append(("LOC", f"L{runway}{suffix}"))

    if runway and re.fullmatch(r"LOC BC(?:\s+[YZWV])?\s+RWY\s+\d{1,2}[LRC]?", name):
        output.append(("LOC_BC", f"LBC{runway}" + (f"-{suffix}" if suffix else "")))
        if suffix:
            output.append(("LOC_BC", f"LBC{runway}{suffix}"))

    loc_bc_circling = re.fullmatch(r"LOC BC-([A-Z])", name)
    if loc_bc_circling:
        output.append(("LOC_BC_CIRCLING", f"LBC-{loc_bc_circling.group(1)}"))

    if runway and re.fullmatch(r"VOR(?:\s+[YZWV])?\s+RWY\s+\d{1,2}[LRC]?", name):
        output.append(("VOR", f"V{runway}" + (f"-{suffix}" if suffix else "")))
        if suffix:
            output.append(("VOR", f"V{runway}{suffix}"))

    if runway and re.fullmatch(r"VOR/DME(?:\s+[YZWV])?\s+RWY\s+\d{1,2}[LRC]?", name):
        output.append(("VOR_DME", f"D{runway}" + (f"-{suffix}" if suffix else "")))
        output.append(("VOR_DME", f"VD{runway}" + (f"-{suffix}" if suffix else "")))
        if suffix:
            output.append(("VOR_DME", f"D{runway}{suffix}"))
            output.append(("VOR_DME", f"VD{runway}{suffix}"))

    vor_circling = re.fullmatch(r"VOR(?: OR GPS)?-([A-Z])", name)
    if vor_circling:
        output.append(("VOR_CIRCLING", f"VOR-{vor_circling.group(1)}"))

    vor_dme_circling = re.fullmatch(r"VOR/DME-([A-Z])", name)
    if vor_dme_circling:
        output.append(("VOR_DME_CIRCLING", f"VDM-{vor_dme_circling.group(1)}"))

    if runway and re.fullmatch(r"NDB(?:/DME)?(?:\s+[YZWV])?\s+RWY\s+\d{1,2}[LRC]?", name):
        output.append(("NDB", f"N{runway}" + (f"-{suffix}" if suffix else "")))
        if suffix:
            output.append(("NDB", f"N{runway}{suffix}"))

    seen: set[str] = set()
    deduped: list[tuple[str, str]] = []
    for family, proc_ident in output:
        if proc_ident not in seen:
            deduped.append((family, proc_ident))
            seen.add(proc_ident)
    return deduped


def procedure_family_key(airport: str, procedure_family: str, chart_name: str, proc_ident: str) -> str:
    runway = normalized_runway(chart_name)
    if runway:
        return f"{airport}|RWY{runway}|{procedure_family}"
    return f"{airport}|{proc_ident}|{procedure_family}"


def load_avoid_sets(
    formal_manifest: Path | None,
    auxiliary_manifest: Path | None,
    avoid_scope: str,
) -> tuple[set[str], set[str], set[str]]:
    formal_rows = read_jsonl(formal_manifest) if formal_manifest else []
    auxiliary_rows = read_jsonl(auxiliary_manifest) if auxiliary_manifest else []

    if avoid_scope == "none":
        rows: list[dict[str, Any]] = []
    elif avoid_scope == "formal_test":
        rows = [row for row in formal_rows if row.get("final_release_split") == "test"]
    elif avoid_scope == "formal_all":
        rows = formal_rows
    elif avoid_scope == "formal_aux_all":
        rows = formal_rows + auxiliary_rows
    else:
        raise ValueError(f"Unsupported avoid scope: {avoid_scope}")

    airports = {clean(row.get("airport")) for row in rows if clean(row.get("airport"))}
    exact = {
        f"{clean(row.get('airport'))}|{clean(row.get('proc_ident'))}"
        for row in rows
        if clean(row.get("airport")) and clean(row.get("proc_ident"))
    }
    family = {
        clean(row.get("family_key") or row.get("procedure_family_key"))
        for row in rows
        if clean(row.get("family_key") or row.get("procedure_family_key"))
    }
    return airports, exact, family


def load_xml_candidates(xml_path: Path, cifp_file: Path, cycle: str) -> list[dict[str, Any]]:
    raw_index = load_cifp_index(cifp_file)
    proc_set_by_airport = {}
    for airport, proc_ident in raw_index:
        proc_set_by_airport.setdefault(airport, set()).add(proc_ident)

    root = ET.parse(xml_path).getroot()
    candidates: list[dict[str, Any]] = []
    for state in root.findall("state_code"):
        state_id = clean(state.attrib.get("ID"))
        for city in state.findall("city_name"):
            city_name = clean(city.attrib.get("ID"))
            volume = clean(city.attrib.get("volume"))
            for airport_node in city.findall("airport_name"):
                airport = clean(airport_node.attrib.get("icao_ident")).upper()
                if not airport.startswith("K"):
                    continue
                airport_name = clean(airport_node.attrib.get("ID"))
                for record in airport_node.findall("record"):
                    if clean(record.findtext("chart_code")) != "IAP":
                        continue
                    chart_name = clean(record.findtext("chart_name"))
                    pdf_name = clean(record.findtext("pdf_name"))
                    if not chart_name or not pdf_name:
                        continue
                    derived = derive_simple_procedure_candidates(chart_name)
                    matches = []
                    for procedure_family, proc_ident in derived:
                        if proc_ident not in proc_set_by_airport.get(airport, set()):
                            continue
                        records = raw_index.get((airport, proc_ident), [])
                        missed = select_missed_records(records, None, proc_ident)
                        if not missed:
                            continue
                        matches.append((procedure_family, proc_ident, records, missed))
                    if len(matches) != 1:
                        continue
                    procedure_family, proc_ident, records, missed = matches[0]
                    chart_id = f"{airport}_{proc_ident}"
                    candidates.append({
                        "chart_id": chart_id,
                        "airport": airport,
                        "proc_ident": proc_ident,
                        "chart_name": chart_name,
                        "pdf_name": pdf_name,
                        "pdf_url": f"https://aeronav.faa.gov/d-tpp/{cycle}/{pdf_name}",
                        "cycle": cycle,
                        "state": state_id,
                        "city": city_name,
                        "volume": volume,
                        "airport_name": airport_name,
                        "procedure_family": procedure_family,
                        "exact_proc_key": f"{airport}|{proc_ident}",
                        "procedure_family_key": procedure_family_key(airport, procedure_family, chart_name, proc_ident),
                        "source": "faa_d_tpp_xml_plus_faa_cifp",
                        "sample_role": "cross_cycle_ood_pilot_only_not_formal_leaderboard",
                        "leg_count": len(missed),
                        "has_holding": any(item["terminator"] in {"HA", "HF", "HM"} for item in missed),
                        "terminator_sequence": [item["terminator"] for item in missed],
                        "raw_cifp_record_count": len(records),
                    })
    return candidates


def select_candidates(
    candidates: list[dict[str, Any]],
    quotas: dict[str, int],
    avoid_airports: set[str],
    avoid_exact: set[str],
    avoid_family: set[str],
    seed: int,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    eligible = [
        row for row in candidates
        if row["airport"] not in avoid_airports
        and row["exact_proc_key"] not in avoid_exact
        and row["procedure_family_key"] not in avoid_family
    ]

    rng = random.Random(seed)
    by_family: dict[str, list[dict[str, Any]]] = {}
    for row in eligible:
        by_family.setdefault(row["procedure_family"], []).append(row)
    for rows in by_family.values():
        rng.shuffle(rows)
        rows.sort(key=lambda row: (
            row["airport"],
            row["proc_ident"],
            row["chart_name"],
        ))
        rng.shuffle(rows)

    selected: list[dict[str, Any]] = []
    selected_airports: set[str] = set()

    def choose_for_family(family: str, target: int) -> None:
        rows = by_family.get(family, [])
        non_holding_first = sorted(rows, key=lambda row: (row["has_holding"], abs(row["leg_count"] - 3), row["airport"]))
        for row in non_holding_first + rows:
            if len([item for item in selected if item["procedure_family"] == family]) >= target:
                return
            if row["airport"] in selected_airports:
                continue
            if row in selected:
                continue
            selected.append(row)
            selected_airports.add(row["airport"])

    for family, target in quotas.items():
        choose_for_family(family, target)

    target_total = sum(quotas.values())
    if len(selected) < target_total:
        remainder = [
            row for row in eligible
            if row not in selected and row["airport"] not in selected_airports
        ]
        rng.shuffle(remainder)
        remainder.sort(key=lambda row: (row["procedure_family"], abs(row["leg_count"] - 3), row["airport"]))
        for row in remainder:
            if len(selected) >= target_total:
                break
            selected.append(row)
            selected_airports.add(row["airport"])

    selected.sort(key=lambda row: (row["procedure_family"], row["airport"], row["proc_ident"]))
    for index, row in enumerate(selected, start=1):
        row["sample_id"] = f"ood2603_{index:03d}"

    summary = {
        "candidate_count": len(candidates),
        "eligible_count": len(eligible),
        "selected_count": len(selected),
        "requested_quotas": quotas,
        "selected_by_family": dict(Counter(row["procedure_family"] for row in selected)),
        "selected_by_leg_count": dict(Counter(str(row["leg_count"]) for row in selected)),
        "selected_holding_count": sum(1 for row in selected if row["has_holding"]),
        "selected_airport_count": len({row["airport"] for row in selected}),
    }
    return selected, summary


def parse_quotas(text: str | None) -> dict[str, int]:
    if not text:
        return dict(DEFAULT_QUOTAS)
    output: dict[str, int] = {}
    for item in text.split(","):
        key, value = item.split("=", 1)
        output[key.strip()] = int(value)
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dtpp-xml", type=Path, required=True)
    parser.add_argument("--cifp-file", type=Path, required=True)
    parser.add_argument("--output-manifest", type=Path, required=True)
    parser.add_argument("--summary-json", type=Path, required=True)
    parser.add_argument("--cycle", default="2603")
    parser.add_argument("--seed", type=int, default=260319)
    parser.add_argument("--quotas", default=None, help="Comma list such as RNAV_RWY_SIMPLE=12,LOC_SIMPLE=10")
    parser.add_argument("--formal-manifest", type=Path, default=None)
    parser.add_argument("--auxiliary-manifest", type=Path, default=None)
    parser.add_argument(
        "--avoid-scope",
        choices=["formal_aux_all", "formal_all", "formal_test", "none"],
        default="formal_aux_all",
    )
    args = parser.parse_args()

    quotas = parse_quotas(args.quotas)
    avoid_airports, avoid_exact, avoid_family = load_avoid_sets(
        args.formal_manifest,
        args.auxiliary_manifest,
        args.avoid_scope,
    )
    candidates = load_xml_candidates(args.dtpp_xml, args.cifp_file, args.cycle)
    selected, summary = select_candidates(candidates, quotas, avoid_airports, avoid_exact, avoid_family, args.seed)
    summary.update({
        "cycle": args.cycle,
        "seed": args.seed,
        "avoid_scope": args.avoid_scope,
        "avoid_airport_count": len(avoid_airports),
        "avoid_exact_proc_count": len(avoid_exact),
        "avoid_family_key_count": len(avoid_family),
    })

    write_jsonl(args.output_manifest, selected)
    write_json(args.summary_json, summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
