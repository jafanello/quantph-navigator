"""Gold set: pick the sample and turn model drafts into a sheet people can correct.

The gold set is a fixed random sample of papers whose tags were drafted by the
strongest model and then corrected by people. `score.py` compares the
pipeline's records with it.

Usage:
  python -m pipeline.gold sample LISTING.json [LISTING.json ...] [--n 100] [--seed 20261211]
      writes gold/sample.json (the same papers every time for a given seed)
  python -m pipeline.gold export
      reads the drafts in WORK/gold_out/, writes gold/draft.csv (kept as drafted)
      and, if it does not exist yet, gold/gold.csv (the copy to correct)

In gold.csv, correct the tag columns in place and put your initials in
`reviewed_by`. Lists are separated by "; ". Only reviewed rows are scored.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from pathlib import Path

from jsonschema import Draft202012Validator

from .arxiv import WORK
from .schema import ROOT, load_taxonomy, model_output_schema
from .validate import validate_file

GOLD_DIR = ROOT / "gold"
GOLD_OUT = WORK / "gold_out"
SEP = "; "
COLUMNS = [
    "id", "title", "url", "announced", "read_from",
    "regime", "layer", "nature", "research_area", "application_area", "impact_field",
    "draft_notes", "reviewed_by", "reviewer_comment",
]


def facets(taxonomy: dict) -> tuple[list[str], list[str]]:
    single = [n for n, f in taxonomy["facets"].items() if f["type"] == "single"]
    multi = [n for n, f in taxonomy["facets"].items() if f["type"] == "multi"]
    return single, multi


def pick_sample(papers: list[dict], n: int, seed: int) -> list[dict]:
    """Random sample, spread over the announcement days in proportion to their size."""
    rng = random.Random(seed)
    by_day: dict[str, list[dict]] = {}
    for p in sorted(papers, key=lambda p: p["id"]):
        by_day.setdefault(p["announced"], []).append(p)
    total = sum(len(v) for v in by_day.values())
    n = min(n, total)
    quota = {day: int(n * len(v) / total) for day, v in by_day.items()}
    # hand out the papers lost to rounding, largest days first
    for day in sorted(by_day, key=lambda d: (-len(by_day[d]), d)):
        if sum(quota.values()) >= n:
            break
        quota[day] += 1
    chosen = []
    for day in sorted(by_day):
        chosen += rng.sample(by_day[day], quota[day])
    return [{"id": p["id"], "announced": p["announced"]} for p in sorted(chosen, key=lambda p: p["id"])]


def draft_row(paper: dict, draft: dict, source: str, taxonomy: dict) -> dict:
    single, multi = facets(taxonomy)
    row = {
        "id": paper["id"],
        "title": paper["title"],
        "url": f"https://arxiv.org/abs/{paper['id']}",
        "announced": paper["announced"],
        "read_from": source,
        "draft_notes": draft.get("notes") or "",
        "reviewed_by": "",
        "reviewer_comment": "",
    }
    for name in single:
        row[name] = draft["tags"][name]
    for name in multi:
        row[name] = SEP.join(draft["tags"][name])
    return row


def read_gold(path: Path, taxonomy: dict) -> dict[str, dict]:
    """Read a gold sheet into {id: {"tags": {...}, "reviewed": bool}}; reject unknown values."""
    single, multi = facets(taxonomy)
    allowed = {n: {v["id"] for v in f["values"]} for n, f in taxonomy["facets"].items()}
    out, problems = {}, []
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            tags = {n: (row.get(n) or "").strip() for n in single}
            for n in multi:
                tags[n] = [v.strip() for v in (row.get(n) or "").split(";") if v.strip()]
            for n in single:
                if tags[n] not in allowed[n]:
                    problems.append(f"{row['id']}: {n} = {tags[n]!r} is not in the taxonomy")
            for n in multi:
                problems += [f"{row['id']}: {n} has {v!r}, not in the taxonomy" for v in tags[n] if v not in allowed[n]]
                facet = taxonomy["facets"][n]
                if not facet.get("min", 0) <= len(tags[n]) <= facet.get("max", len(allowed[n])):
                    problems.append(f"{row['id']}: {n} has {len(tags[n])} values")
            out[row["id"]] = {"tags": tags, "reviewed": bool((row.get("reviewed_by") or "").strip())}
    if problems:
        raise ValueError("gold sheet has invalid values:\n  " + "\n  ".join(problems))
    return out


def _write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    s = sub.add_parser("sample")
    s.add_argument("listings", nargs="+", type=Path)
    s.add_argument("--n", type=int, default=100)
    s.add_argument("--seed", type=int, default=20261211)
    sub.add_parser("export")
    args = ap.parse_args()
    sample_path = GOLD_DIR / "sample.json"

    if args.command == "sample":
        papers = [p for path in args.listings for p in json.loads(path.read_text())["papers"]]
        chosen = pick_sample(papers, args.n, args.seed)
        GOLD_DIR.mkdir(exist_ok=True)
        sample_path.write_text(json.dumps({"seed": args.seed, "drawn_from": len(papers), "papers": chosen}, indent=1) + "\n")
        days = sorted({p["announced"] for p in chosen})
        print(f"{len(chosen)} papers from {len(papers)} over {len(days)} days -> {sample_path.relative_to(ROOT)}")
        return

    taxonomy = load_taxonomy()
    validator = Draft202012Validator(model_output_schema(taxonomy))
    listed = {}
    for path in sorted((WORK / "listing").glob("*.json")):
        listed.update({p["id"]: p for p in json.loads(path.read_text())["papers"]})
    rows, missing = [], []
    for entry in json.loads(sample_path.read_text())["papers"]:
        pid = entry["id"]
        path = GOLD_OUT / f"{pid}.json"
        if not path.exists():
            missing.append(f"{pid}: no draft")
            continue
        errors = validate_file(path, validator, allow_notes=True)
        draft = {} if errors else json.loads(path.read_text())
        if errors:
            missing.append(f"{pid}: {errors[0]}")
            continue
        refs = WORK / "refs" / f"{pid}.json"
        source = json.loads(refs.read_text()).get("source", "abstract") if refs.exists() else "abstract"
        rows.append(draft_row(listed[pid], draft, source, taxonomy))
    _write_csv(GOLD_DIR / "draft.csv", rows)
    print(f"{len(rows)} drafts -> gold/draft.csv")
    if not (GOLD_DIR / "gold.csv").exists():
        _write_csv(GOLD_DIR / "gold.csv", rows)
        print("created gold/gold.csv for correction")
    else:
        print("gold/gold.csv already exists and was left untouched")
    for line in missing:
        print("MISSING", line)


if __name__ == "__main__":
    main()
