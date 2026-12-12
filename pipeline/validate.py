"""Validate classifier output files against the schema generated from taxonomy.yaml.

Usage:  python -m pipeline.validate ID [ID ...]         # checks work/model_out/<ID>.json
        python -m pipeline.validate --gold ID [ID ...]  # checks work/gold_out/<ID>.json,
                                                        # which may carry a "notes" string
Exit code 0 when every file is valid, 1 otherwise. Errors are printed one per
line so the classifier can fix them.

Besides the schema, a classifier output is checked against the paper it was
written from (work/input/<ID>.md, when that file is there): no field may repeat
COPY_LIMIT or more consecutive words of the paper. Summaries are written in our
own words; this is the test for it.
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

from jsonschema import Draft202012Validator

from .arxiv import WORK
from .schema import load_taxonomy, model_output_schema

MODEL_OUT = WORK / "model_out"

# A run of this many consecutive words taken from the paper counts as copied.
# Shared technical phrases are shorter; a sentence or a long clause is not.
COPY_LIMIT = 15


def _words(text: str) -> list[str]:
    return re.sub(r"[^a-z0-9 ]", " ", text.lower()).split()


def longest_shared_run(text: str, source_words: list[str], index: dict[str, list[int]]) -> tuple[int, str]:
    """Length of the longest run of consecutive words of `text` found in the source, and that run."""
    words = _words(text)
    best, end, prev = 0, 0, {}
    for i, word in enumerate(words):
        cur = {}
        for j in index.get(word, ()):
            cur[j] = prev.get(j - 1, 0) + 1
            if cur[j] > best:
                best, end = cur[j], i + 1
        prev = cur
    return best, " ".join(words[end - best:end])


def _text_fields(node, path: str = ""):
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, dict):
        for key, value in node.items():
            yield from _text_fields(value, f"{path}/{key}" if path else key)
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _text_fields(value, f"{path}/{i}")


def copied_text_errors(record: dict, source: str, limit: int = COPY_LIMIT) -> list[str]:
    """One error per field that repeats `limit` or more consecutive words of the paper.

    The header of the input file (title, authors, categories) is left out, so a
    field may name the paper's title.
    """
    body = source.split("## Abstract", 1)[-1]
    source_words = _words(body)
    index: dict[str, list[int]] = defaultdict(list)
    for j, word in enumerate(source_words):
        index[word].append(j)
    errors = []
    for path, text in _text_fields({k: v for k, v in record.items() if k not in ("id", "taxonomy_version", "tags")}):
        n, run = longest_shared_run(text, source_words, index)
        if n >= limit:
            errors.append(f"{path}: repeats {n} consecutive words of the paper (\"{run}\"); "
                          f"rewrite it in your own words, at most {limit - 1} consecutive words may match")
    return errors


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
    errors = validate_record(record, validator, expected_id=path.stem) + extra
    # Only a classifier output sits next to the paper text it was written from.
    source = path.parent.parent / "input" / f"{path.stem}.md"
    if not errors and not allow_notes and source.exists():
        errors += copied_text_errors(record, source.read_text())
    return errors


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
