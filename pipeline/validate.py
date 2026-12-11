"""Validate classifier output files against the schema generated from taxonomy.yaml.

Usage:  python -m pipeline.validate ID [ID ...]      # checks work/model_out/<ID>.json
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


def validate_file(path: Path, validator: Draft202012Validator) -> list[str]:
    if not path.exists():
        return ["file missing"]
    try:
        record = json.loads(path.read_text())
    except json.JSONDecodeError as err:
        return [f"not valid JSON: {err}"]
    return validate_record(record, validator, expected_id=path.stem)


def main(argv: list[str]) -> int:
    validator = Draft202012Validator(model_output_schema(load_taxonomy()))
    bad = 0
    for pid in argv:
        errors = validate_file(MODEL_OUT / f"{pid}.json", validator)
        if errors:
            bad += 1
            for e in errors:
                print(f"INVALID {pid}: {e}")
        else:
            print(f"ok {pid}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
