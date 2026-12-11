"""List the current announcement day's quant-ph new submissions and cross-lists.

Source of truth for "which papers were announced today" is the listing page
arxiv.org/list/<category>/new. It covers exactly one announcement day, is
split into new submissions, cross-lists and replacements, and is updated a few
hours before the RSS feed. Replacements are dropped (out of scope for v1).
The RSS feed carries the same day and can be used instead (--source rss).
Metadata is then enriched from the arXiv API (version, dates, comments, DOI).

Usage:  python -m pipeline.list_day [--category quant-ph] [--source page|rss] [--no-api]
Writes: work/listing/YYYY-MM-DD.json
"""

from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime

from bs4 import BeautifulSoup

from .arxiv import WORK, fetch

NS = {
    "arxiv": "http://arxiv.org/schemas/atom",
    "dc": "http://purl.org/dc/elements/1.1/",
    "atom": "http://www.w3.org/2005/Atom",
}
KEEP = {"new", "cross"}
_DESC = re.compile(r"arXiv:(\S+?)v(\d+)\s+Announce Type:\s*\S+\s*Abstract:\s*(.*)", re.S)


def _clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def parse_rss(xml_bytes: bytes) -> dict:
    """Parse an rss.arxiv.org feed into {date, counts, papers}."""
    channel = ET.fromstring(xml_bytes).find("channel")
    pub = channel.findtext("pubDate")
    date = parsedate_to_datetime(pub).date().isoformat() if pub else None
    counts: dict[str, int] = {}
    papers = []
    for item in channel.findall("item"):
        kind = _clean(item.findtext("arxiv:announce_type", namespaces=NS))
        counts[kind] = counts.get(kind, 0) + 1
        if kind not in KEEP:
            continue
        m = _DESC.match(item.findtext("description") or "")
        if not m:
            continue
        categories = [c.text for c in item.findall("category")]
        papers.append(
            {
                "id": m.group(1),
                "version": int(m.group(2)),
                "title": _clean(item.findtext("title")),
                "authors": [a.strip() for a in (item.findtext("dc:creator", namespaces=NS) or "").split(",") if a.strip()],
                "abstract": _clean(m.group(3)),
                "categories": categories,
                "primary_category": categories[0] if categories else None,
                "announce_type": kind,
                "is_cross_list": kind == "cross",
                "license": _clean(item.findtext("dc:rights", namespaces=NS)) or None,
                "announced": date,
            }
        )
    return {"date": date, "counts": counts, "papers": papers}


_SECTIONS = {"new submissions": "new", "cross submissions": "cross", "replacement submissions": "replace"}
_SHOWING = re.compile(r"showing (\d+) of (\d+) entries")
_CODE = re.compile(r"\(([A-Za-z\-]+(?:\.[A-Za-z\-]+)?)\)\s*$")
_DAY = re.compile(r"Showing new listings for \w+, (\d+ \w+ \d{4})")


def parse_listing_page(html: bytes | str) -> dict:
    """Parse arxiv.org/list/<category>/new into {date, counts, papers}."""
    soup = BeautifulSoup(html, "lxml")
    date = None
    counts: dict[str, int] = {}
    papers = []
    for h3 in soup.find_all("h3"):
        heading = _clean(h3.get_text())
        day = _DAY.match(heading)
        if day:
            date = datetime.strptime(day.group(1), "%d %B %Y").date().isoformat()
            continue
        kind = next((v for k, v in _SECTIONS.items() if heading.lower().startswith(k)), None)
        if kind is None:
            continue
        shown = _SHOWING.search(heading)
        if shown and shown.group(1) != shown.group(2):
            raise ValueError(f"listing page is paginated ({heading}); refusing a partial day")
        entries = h3.find_parent("dl").find_all("dt")
        counts[kind] = len(entries)
        if kind not in KEEP:
            continue
        for dt in entries:
            link = dt.find("a", title="Abstract")
            dd = dt.find_next_sibling("dd")
            if link is None or dd is None:
                continue
            html_link = dt.find("a", title="View HTML")
            version = re.search(r"v(\d+)$", html_link["href"]) if html_link else None
            for descriptor in dd.select("span.descriptor"):
                descriptor.extract()
            subjects = dd.select_one(".list-subjects")
            categories = []
            for part in (subjects.get_text() if subjects else "").split(";"):
                code = _CODE.search(part.strip())
                if code:
                    categories.append(code.group(1))
            primary = dd.select_one(".primary-subject")
            primary_code = _CODE.search(primary.get_text().strip()) if primary else None
            abstract = dd.find("p", class_="mathjax")
            papers.append(
                {
                    "id": link["href"].rsplit("/abs/", 1)[-1],
                    "version": int(version.group(1)) if version else None,
                    "title": _clean(dd.select_one(".list-title").get_text()),
                    "authors": [_clean(a.get_text()) for a in dd.select(".list-authors a")],
                    "abstract": _clean(abstract.get_text()) if abstract else "",
                    "categories": categories,
                    "primary_category": primary_code.group(1) if primary_code else (categories[0] if categories else None),
                    "announce_type": kind,
                    "is_cross_list": kind == "cross",
                    "license": None,
                    "announced": date,
                }
            )
    if date is None:
        raise ValueError("listing page has no announcement date")
    return {"date": date, "counts": counts, "papers": papers}


def enrich_from_api(papers: list[dict]) -> None:
    """Add clean authors, dates, comment, DOI, journal ref from the arXiv API."""
    by_id = {p["id"]: p for p in papers}
    ids = list(by_id)
    for start in range(0, len(ids), 100):
        chunk = ids[start : start + 100]
        url = "https://export.arxiv.org/api/query?max_results=100&id_list=" + ",".join(chunk)
        status, body = fetch(url)
        if status != 200:
            continue
        for entry in ET.fromstring(body).findall("atom:entry", NS):
            raw_id = entry.findtext("atom:id", namespaces=NS) or ""
            m = re.search(r"abs/(.+?)(v\d+)?$", raw_id)
            if not m or m.group(1) not in by_id:
                continue
            p = by_id[m.group(1)]
            if m.group(2) and not p.get("version"):
                p["version"] = int(m.group(2)[1:])
            authors = [_clean(a.findtext("atom:name", namespaces=NS)) for a in entry.findall("atom:author", NS)]
            if authors:
                p["authors"] = authors
            p["submitted"] = entry.findtext("atom:published", namespaces=NS)
            p["updated"] = entry.findtext("atom:updated", namespaces=NS)
            p["comment"] = _clean(entry.findtext("arxiv:comment", namespaces=NS)) or None
            p["journal_ref"] = _clean(entry.findtext("arxiv:journal_ref", namespaces=NS)) or None
            p["doi"] = _clean(entry.findtext("arxiv:doi", namespaces=NS)) or None
            prim = entry.find("arxiv:primary_category", NS)
            if prim is not None:
                p["primary_category"] = prim.get("term")
            # The listing page leaves out alias categories (math.IT for cs.IT); the API has them all.
            terms = [c.get("term") for c in entry.findall("atom:category", NS) if c.get("term")]
            if terms:
                p["categories"] = [p["primary_category"]] + [t for t in terms if t != p["primary_category"]]
            p["metadata_source"] = "api"
    for p in papers:
        p.setdefault("metadata_source", "listing")
        p["version"] = p.get("version") or 1


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--category", default="quant-ph")
    ap.add_argument("--source", choices=["page", "rss"], default="page")
    ap.add_argument("--no-api", action="store_true", help="skip API enrichment")
    args = ap.parse_args()

    if args.source == "page":
        url = f"https://arxiv.org/list/{args.category}/new"
    else:
        url = f"https://rss.arxiv.org/rss/{args.category}"
    status, body = fetch(url)
    if status != 200:
        raise SystemExit(f"{url} returned {status}")
    listing = parse_listing_page(body) if args.source == "page" else parse_rss(body)
    listing["source"] = args.source
    if not args.no_api:
        enrich_from_api(listing["papers"])
    listing["category"] = args.category

    out = WORK / "listing" / f"{listing['date']}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(listing, indent=2, ensure_ascii=False) + "\n")
    n_cross = sum(p["is_cross_list"] for p in listing["papers"])
    print(f"{listing['date']}: {args.source} counts {listing['counts']}")
    print(f"kept {len(listing['papers'])} papers ({len(listing['papers']) - n_cross} new, {n_cross} cross-lists) -> {out}")


if __name__ == "__main__":
    main()
