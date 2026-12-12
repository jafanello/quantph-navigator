"""Build the static site from the canonical records.

Reads data/papers/**.json, data/coverage/*.json and taxonomy.yaml, copies the
hand-written pages in site/ and writes the derived data the pages load:

  data/meta.json            taxonomy, list of days, months with a search shard
  data/day/DATE.json        everything shown for one announcement day
  data/day/DATE.x.json      per-paper links for that day: cited papers, citing
                            papers and the authors' other archived papers
  data/ids/YYMM.json        paper id -> announcement day (for paper pages)
  data/search/YYYY-MM.json  slim rows for keyword search, one file per month
  data/people/YYYY-MM.json  slimmer rows (no summary, no keywords) for the affiliations page
  data/trends.json          papers per tag per day
  data/status.json          coverage reports and what the archive was built with

Nothing here is canonical: every file can be regenerated from the records.
Only metadata, our own summaries and tags, identifiers, and the affiliations that
the arXiv HTML author block marks (see pipeline/affiliations.py) are written.

Usage:
  python -m pipeline.build_site [--out _site] [--records data/papers]
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import tomllib
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from .affiliations import site_affiliations
from .schema import ROOT, load_taxonomy

SITE_SRC = ROOT / "site"
MAX_AUTHOR_PAPERS = 8   # other archived papers listed per author
MAX_AUTHORS_LINKED = 25  # authors of one paper for which other papers are listed
PEOPLE_FIELDS = ("id", "d", "t", "a", "f", "g", "x")  # what the affiliations page needs from a search row
TREND_FACETS = ("regime", "layer", "nature", "research_area", "application_area", "impact_field")


def load_records(folder: Path) -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted(folder.rglob("*.json"))]


def base_id(arxiv_id: str) -> str:
    """Drop a version suffix: 2612.06471v2 -> 2612.06471."""
    return re.sub(r"v\d+$", "", arxiv_id.strip())


def sort_key(rec: dict) -> tuple:
    """New submissions first, then cross-lists; each by id, as on the arXiv listing."""
    return (rec["is_cross_list"], rec["id"])


def day_entry(rec: dict) -> dict:
    """What the daily page, the key-facts view and the paper page show for one paper."""
    c = rec["classification"]
    return {
        "id": rec["id"],
        "v": rec["version"],
        "title": rec["title"],
        "authors": rec["authors"],
        "aff": site_affiliations(rec),
        "abstract": rec["abstract"],
        "cats": rec["categories"],
        "primary": rec["primary_category"],
        "cross": rec["is_cross_list"],
        "submitted": rec["submitted"],
        "comment": rec["comment"],
        "journal_ref": rec["journal_ref"],
        "doi": rec["doi"],
        "license": rec["license"],
        "source": rec["source"],
        "truncated": rec["truncated"],
        "tags": c["tags"],
        "conf": c["confidence"],
        "summary": c["summary"],
        "facts": c["key_facts"],
        "keywords": c["keywords"],
        "builds_on": c["builds_on"],
        "model": c["model"],
        "effort": c["effort"],
        "taxonomy": c["taxonomy_version"],
    }


def search_row(rec: dict) -> dict:
    c = rec["classification"]
    return {
        "id": rec["id"],
        "d": rec["announced"],
        "t": rec["title"],
        "a": rec["authors"],
        "f": site_affiliations(rec),
        "k": c["keywords"],
        "s": c["summary"],
        "g": c["tags"],
        "x": rec["is_cross_list"],
    }


def link_tables(records: list[dict]) -> tuple[dict, dict, dict]:
    """Citations inside the archive and papers per author name.

    Returns (cites, cited_by, by_author): cites[id] is the paper's references as
    {"archive": [ids in the archive], "arxiv": [other arXiv ids], "dois": [...], "n": total};
    cited_by[id] lists archived papers citing it; by_author[name] lists ids, newest first.
    """
    known = {r["id"] for r in records}
    cites, cited_by, by_author = {}, defaultdict(list), defaultdict(list)
    for rec in records:
        inside, outside, dois = [], [], []
        for ref in rec["references"]:
            for raw in ref["arxiv_ids"]:
                rid = base_id(raw)
                if rid == rec["id"]:
                    continue
                target = inside if rid in known else outside
                if rid not in target:
                    target.append(rid)
            if not ref["arxiv_ids"]:
                dois += [d for d in ref["dois"] if d not in dois]
        cites[rec["id"]] = {"archive": inside, "arxiv": outside, "dois": dois, "n": len(rec["references"])}
        for rid in inside:
            cited_by[rid].append(rec["id"])
        for name in rec["authors"]:
            by_author[name].append(rec["id"])
    order = {r["id"]: (r["announced"], r["id"]) for r in records}
    for ids in list(by_author.values()) + list(cited_by.values()):
        ids.sort(key=order.get, reverse=True)
    return cites, dict(cited_by), dict(by_author)


def day_links(day: list[dict], cites: dict, cited_by: dict, by_author: dict, titles: dict) -> dict:
    papers, mentioned = {}, set()
    for rec in day:
        others = {}
        for name in rec["authors"][:MAX_AUTHORS_LINKED]:
            ids = [i for i in by_author[name] if i != rec["id"]][:MAX_AUTHOR_PAPERS]
            if ids:
                others[name] = ids
        entry = {"cites": cites[rec["id"]], "cited_by": cited_by.get(rec["id"], []), "by_author": others}
        papers[rec["id"]] = entry
        mentioned.update(entry["cites"]["archive"], entry["cited_by"], *others.values())
    return {"papers": papers, "titles": {i: titles[i] for i in sorted(mentioned)}}


def trends(by_day: dict[str, list[dict]], taxonomy: dict) -> dict:
    days = sorted(by_day)
    out = {"days": days, "totals": [len(by_day[d]) for d in days], "facets": {}}
    for facet in TREND_FACETS:
        values = [v["id"] for v in taxonomy["facets"][facet]["values"]]
        counts = {v: [0] * len(days) for v in values}
        for i, day in enumerate(days):
            for rec in by_day[day]:
                tag = rec["classification"]["tags"][facet]
                for value in tag if isinstance(tag, list) else [tag]:
                    counts[value][i] += 1
        out["facets"][facet] = counts
    return out


def status(records: list[dict], coverage_dir: Path, taxonomy: dict, now: str) -> dict:
    runs = [json.loads(p.read_text()) for p in sorted(coverage_dir.glob("*.json"), reverse=True)]
    for run in runs:  # a failure entry also carries the listing metadata needed for a retry; the site needs the id only
        run["failures"] = [{"id": f["id"], "errors": f.get("errors", [])[:3]} if isinstance(f, dict) else {"id": f, "errors": []}
                           for f in run.get("failures", [])]
    return {
        "generated_at": now,
        "taxonomy_version": taxonomy["version"],
        "papers": len(records),
        "days": len({r["announced"] for r in records}),
        "models": dict(Counter(f'{r["classification"]["model"]} / effort {r["classification"]["effort"] or "default"}'
                               for r in records).most_common()),
        "taxonomy_versions": dict(Counter(r["classification"]["taxonomy_version"] for r in records)),
        "read_from": dict(Counter(r["source"] for r in records)),
        "runs": runs,
    }


def site_taxonomy(taxonomy: dict) -> dict:
    facets = {}
    for name, facet in taxonomy["facets"].items():
        facets[name] = {
            "label": facet["label"],
            "type": facet["type"],
            "question": facet.get("question", ""),
            "values": [{"id": v["id"], "label": v["label"], "definition": v["definition"]} for v in facet["values"]],
        }
    return {"version": taxonomy["version"], "facets": facets}


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n")


def repo_name() -> str:
    config = tomllib.loads((ROOT / "pyproject.toml").read_text())
    return config.get("tool", {}).get("quantph-navigator", {}).get("repo", "")


def build(records: list[dict], coverage_dir: Path, taxonomy: dict, out: Path, now: str, repo: str) -> dict:
    """Write every derived file under out/data and return meta.json's content."""
    data = out / "data"
    written: set[Path] = set()

    def write(path: Path, content) -> None:
        written.add(path)
        _write(path, content)

    by_day: dict[str, list[dict]] = defaultdict(list)
    for rec in records:
        by_day[rec["announced"]].append(rec)
    for day in by_day.values():
        day.sort(key=sort_key)
    cites, cited_by, by_author = link_tables(records)
    titles = {r["id"]: [r["title"], r["announced"]] for r in records}

    ids: dict[str, dict] = defaultdict(dict)
    months: dict[str, list] = defaultdict(list)
    for date, day in sorted(by_day.items()):
        write(data / "day" / f"{date}.json", {"date": date, "papers": [day_entry(r) for r in day]})
        write(data / "day" / f"{date}.x.json", day_links(day, cites, cited_by, by_author, titles))
        for rec in day:
            ids[rec["id"].split(".")[0].replace("/", "_")][rec["id"]] = date
            months[date[:7]].append(search_row(rec))
    for prefix, table in ids.items():
        write(data / "ids" / f"{prefix}.json", table)
    for month, rows in months.items():
        write(data / "search" / f"{month}.json", rows)
        write(data / "people" / f"{month}.json", [{k: r[k] for k in PEOPLE_FIELDS} for r in rows])
    write(data / "trends.json", trends(by_day, taxonomy))
    write(data / "status.json", status(records, coverage_dir, taxonomy, now))
    meta = {
        "build": now,
        "repo": repo,
        "taxonomy": site_taxonomy(taxonomy),
        "days": [{"date": d, "n": len(day), "cross": sum(r["is_cross_list"] for r in day)}
                 for d, day in sorted(by_day.items())],
        "months": sorted(months, reverse=True),
    }
    write(data / "meta.json", meta)
    # Remove what an earlier build left behind, file by file. The folder itself is never deleted and
    # recreated: a file-sync client watching the output can rename a folder that vanishes mid-sync.
    for path in sorted(data.rglob("*"), reverse=True):
        if path.is_file() and path not in written:
            path.unlink()
        elif path.is_dir() and not any(path.iterdir()):
            path.rmdir()
    return meta


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, default=ROOT / "_site")
    ap.add_argument("--records", type=Path, default=ROOT / "data" / "papers")
    ap.add_argument("--coverage", type=Path, default=ROOT / "data" / "coverage")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for src in SITE_SRC.iterdir():
        if src.is_file():
            shutil.copy2(src, args.out / src.name)
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    records = load_records(args.records)
    meta = build(records, args.coverage, load_taxonomy(), args.out, now, repo_name())
    size = sum(p.stat().st_size for p in args.out.rglob("*") if p.is_file())
    print(f"{len(records)} papers over {len(meta['days'])} days -> {args.out} ({size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
