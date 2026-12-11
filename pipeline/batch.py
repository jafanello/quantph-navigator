"""Group papers into small batches for the classifier subagents.

A batch holds at most three papers and at most MAX_CHARS characters of input,
so that one subagent's whole conversation stays under 100,000 tokens, where
the cheapest model's lower price applies. Measured on 2026-12-11: about
1.9 characters per token for paper text, plus about 26,000 tokens for the
agent's instructions, the taxonomy and its own output.

Papers that already have a valid classifier output are left out, so the
command can be re-run after an interruption.

Usage:  python -m pipeline.batch LISTING.json [--ids a,b,c]
Prints one batch per line: space-separated arXiv IDs.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from jsonschema import Draft202012Validator

from .arxiv import WORK
from .schema import load_taxonomy, model_output_schema
from .validate import MODEL_OUT, validate_file

MAX_PAPERS = 3
MAX_CHARS = 130_000


def make_batches(sizes: dict[str, int], max_papers: int = MAX_PAPERS, max_chars: int = MAX_CHARS) -> list[list[str]]:
    """Greedy packing in the given order; a paper larger than the limit gets its own batch."""
    batches: list[list[str]] = []
    current: list[str] = []
    used = 0
    for pid, size in sizes.items():
        if current and (len(current) >= max_papers or used + size > max_chars):
            batches.append(current)
            current, used = [], 0
        current.append(pid)
        used += size
    if current:
        batches.append(current)
    return batches


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("listing", type=Path)
    ap.add_argument("--ids", help="comma-separated subset")
    args = ap.parse_args()

    ids = [p["id"] for p in json.loads(args.listing.read_text())["papers"]]
    if args.ids:
        wanted = set(args.ids.split(","))
        ids = [i for i in ids if i in wanted]
    validator = Draft202012Validator(model_output_schema(load_taxonomy()))
    sizes = {}
    for pid in ids:
        source = WORK / "input" / f"{pid}.md"
        if not source.exists():
            continue  # not downloaded yet; coverage will report it
        if not validate_file(MODEL_OUT / f"{pid}.json", validator):
            continue  # already classified and valid
        sizes[pid] = len(source.read_text())
    for batch in make_batches(sizes):
        print(" ".join(batch))


if __name__ == "__main__":
    main()
