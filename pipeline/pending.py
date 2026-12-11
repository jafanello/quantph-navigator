"""Rebuild the listings of recent days that still have failed papers.

The daily run retries yesterday's failures before it starts on today's papers.
Working files do not survive between runs, so the listing of an earlier day is
rebuilt from what the repository holds: the records already published for that
day, and the listing metadata that every failure entry in the day's coverage
file carries. Nothing is fetched from arXiv.

Usage:  python -m pipeline.pending [--days 7] [--records data/papers] [--coverage data/coverage]
Writes: WORK/listing/<date>.json for each day with failures
Prints: one line per such day: "<date> <id>,<id>,..." (the papers to retry)
"""

from __future__ import annotations

import argparse
import json
from datetime import date, timedelta
from pathlib import Path

from .arxiv import ROOT, WORK
from .assemble import METADATA_FIELDS


def pending(coverage_dir: Path, records_dir: Path, since: str) -> dict[str, tuple[dict, list[str]]]:
    """Map each day on or after `since` that has retryable failures to (listing, failed ids)."""
    out = {}
    for path in sorted(coverage_dir.glob("*.json")):
        cov = json.loads(path.read_text())
        day = cov["date"]
        failed = [f for f in cov.get("failures", []) if isinstance(f, dict) and f.get("paper")]
        if day < since or not failed:
            continue
        papers = []
        for rec_path in sorted((records_dir / day[:4] / day[5:7]).glob("*.json")):
            rec = json.loads(rec_path.read_text())
            if rec["announced"] == day:
                papers.append({k: rec.get(k) for k in METADATA_FIELDS})
        have = {p["id"] for p in papers}
        retry = [f["paper"] for f in failed if f["id"] not in have]
        if retry:
            out[day] = ({"date": day, "papers": papers + retry, "source": "rebuilt"}, [p["id"] for p in retry])
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--days", type=int, default=7, help="how far back to look")
    ap.add_argument("--records", type=Path, default=ROOT / "data" / "papers")
    ap.add_argument("--coverage", type=Path, default=ROOT / "data" / "coverage")
    args = ap.parse_args()
    since = (date.today() - timedelta(days=args.days)).isoformat()
    for day, (listing, ids) in pending(args.coverage, args.records, since).items():
        out = WORK / "listing" / f"{day}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(listing, indent=2, ensure_ascii=False) + "\n")
        print(day, ",".join(ids))


if __name__ == "__main__":
    main()
