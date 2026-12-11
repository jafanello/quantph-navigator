"""Validate classifier output files against the schema generated from taxonomy.yaml.

Usage:  python -m pipeline.validate ID [ID ...]         # checks work/model_out/<ID>.json
        python -m pipeline.validate --gold ID [ID ...]  # checks work/gold_out/<ID>.json,
                                                        # which may carry a "notes" string
Exit code 0 when every file is valid, 1 otherwise. Errors are printed one per
line so the classifier can fix them.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

from .arxiv import WORK
from .schema import load_taxonomy, model_output_schema

MODEL_OUT = WORK / "model_out"


def validate_record(record: dict, validator: Draft202012Validator, expected_id: str | None = None) -> list[str]:
    errors = [
        f"{'/'.join(str(p) for p in e.absolute_path) or '(root)'}: {e.message}"
        for e in sorted(validator.iter_errors(record), key=lambda e: list(e.absolute_path))
    ]
    if expected_id and record.get("id") != expected_id:
        errors.append(f"id: expected {expected_id}, found {record.get('id')!r}")
    return errors


def validate_file(path: Path, validator: Draft202012Validator, allow_notes: bool = False) -> list[str]:
    if not path.exists():
        return ["file missing"]
    try:
        record = json.loads(path.read_text())
    except json.JSONDecodeError as err:
        return [f"not valid JSON: {err}"]
    extra = []
    if allow_notes and isinstance(record, dict) and "notes" in record:
        notes = record.pop("notes")
        if not isinstance(notes, str) or len(notes) > 400:
            extra.append("notes: must be a string of at most 400 characters")
    return validate_record(record, validator, expected_id=path.stem) + extra


def main(argv: list[str]) -> int:
    gold = "--gold" in argv
    folder = WORK / "gold_out" if gold else MODEL_OUT
    validator = Draft202012Validator(model_output_schema(load_taxonomy()))
    bad = 0
    for pid in (a for a in argv if a != "--gold"):
        errors = validate_file(folder / f"{pid}.json", validator, allow_notes=gold)
        if errors:
            bad += 1
            for e in errors:
                print(f"INVALID {pid}: {e}")
        else:
            print(f"ok {pid}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
