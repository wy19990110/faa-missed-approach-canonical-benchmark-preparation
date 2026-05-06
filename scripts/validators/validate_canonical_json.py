#!/usr/bin/env python3
"""Validate canonical JSON or JSONL records against a JSON Schema."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Iterable

from jsonschema import Draft202012Validator


def iter_records(path: Path) -> Iterable[tuple[int, Any]]:
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return
    if path.suffix == ".jsonl":
        for line_no, line in enumerate(text.splitlines(), start=1):
            if line.strip():
                yield line_no, json.loads(line)
    else:
        obj = json.loads(text)
        if isinstance(obj, list):
            for index, record in enumerate(obj, start=1):
                yield index, record
        else:
            yield 1, obj


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", required=True)
    parser.add_argument("--input", required=True)
    args = parser.parse_args()

    schema_path = Path(args.schema)
    input_path = Path(args.input)
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)

    checked = 0
    failures: list[str] = []
    for line_no, record in iter_records(input_path):
        checked += 1
        errors = sorted(validator.iter_errors(record), key=lambda err: list(err.path))
        for error in errors:
            path = ".".join(str(part) for part in error.path) or "<root>"
            failures.append(f"{input_path}:{line_no}:{path}: {error.message}")

    if failures:
        for failure in failures:
            print(failure)
        return 1

    print(f"validated {checked} record(s) against {schema_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
