"""Merge validated classifier output with arXiv metadata into paper records.

A record is written only when the classifier output passes validation; it is
never published half-valid. Papers without a valid output go to the failure
list, and the coverage of the listing is reported.

Usage:  python -m pipeline.assemble LISTING.json --model MODEL [--out DIR] [--ids a,b]
Writes: <out>/YYYY/MM/<id>.json  (default out: WORK/records until the taxonomy
        is approved; data/papers afterwards) and WORK/coverage/<date>.json
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from jsonschema import Draft202012Validator

from .arxiv import WORK
from .schema import RECORD_SCHEMA_VERSION, load_taxonomy, model_output_schema, record_schema
from .validate import MODEL_OUT, validate_file

METADATA_FIELDS = (
    "id", "version", "title", "authors", "abstract", "categories", "primary_category",
    "is_cross_list", "announced", "submitted", "license", "comment", "journal_ref", "doi",
)


def build_record(paper: dict, model_out: dict, refs: dict, model: str, effort: str | None, now: str) -> dict:
    record = {"schema_version": RECORD_SCHEMA_VERSION}
    record.update({k: paper.get(k) for k in METADATA_FIELDS})
    record["source"] = refs.get("source", "abstract")
    record["fulltext_chars"] = refs.get("fulltext_chars")
    record["truncated"] = refs.get("truncated")
    record["classification"] = {
        "taxonomy_version": model_out["taxonomy_version"],
        "model": model,
        "effort": effort,
        "classified_at": now,
        **{k: model_out[k] for k in ("tags", "confidence", "summary", "key_facts", "keywords", "builds_on")},
    }
    record["references"] = refs.get("references", [])
    return record


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("listing", type=Path)
    ap.add_argument("--model", required=True, help="model that produced the classifications")
    ap.add_argument("--effort", help="reasoning effort the model ran at")
    ap.add_argument("--out", type=Path, default=WORK / "records")
    ap.add_argument("--ids", help="comma-separated subset; coverage is then reported against it")
    args = ap.parse_args()

    listing = json.loads(args.listing.read_text())
    papers = listing["papers"]
    if args.ids:
        wanted = set(args.ids.split(","))
        papers = [p for p in papers if p["id"] in wanted]

    taxonomy = load_taxonomy()
    validator = Draft202012Validator(model_output_schema(taxonomy))
    record_validator = Draft202012Validator(record_schema(taxonomy))
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    done, failures = [], []
    for paper in papers:
        pid = paper["id"]
        errors = validate_file(MODEL_OUT / f"{pid}.json", validator)
        if errors:
            failures.append({"id": pid, "errors": errors})
            continue
        refs_path = WORK / "refs" / f"{pid}.json"
        refs = json.loads(refs_path.read_text()) if refs_path.exists() else {}
        record = build_record(paper, json.loads((MODEL_OUT / f"{pid}.json").read_text()), refs, args.model, args.effort, now)
        record_errors = [e.message for e in record_validator.iter_errors(record)]
        if record_errors:
            failures.append({"id": pid, "errors": record_errors})
            continue
        yy, mm = paper["announced"][:4], paper["announced"][5:7]
        path = args.out / yy / mm / f"{pid}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n")
        done.append(pid)

    coverage = {
        "date": listing["date"],
        "listed": len(papers),
        "valid": len(done),
        "coverage": round(len(done) / len(papers), 4) if papers else None,
        "fulltext": sum(
            json.loads((WORK / "refs" / f"{pid}.json").read_text()).get("source") == "fulltext"
            for pid in done if (WORK / "refs" / f"{pid}.json").exists()
        ),
        "failures": failures,
        "model": args.model,
        "run_at": now,
    }
    cov_path = WORK / "coverage" / f"{listing['date']}.json"
    cov_path.parent.mkdir(parents=True, exist_ok=True)
    cov_path.write_text(json.dumps(coverage, indent=2) + "\n")
    print(json.dumps({k: v for k, v in coverage.items() if k != "failures"}))
    for f in failures:
        print(f"FAILED {f['id']}: {f['errors'][0]}")


if __name__ == "__main__":
    main()
