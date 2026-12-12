"""Download a paper's arXiv HTML full text and turn it into model input.

For each paper in a listing:
- GET https://arxiv.org/html/<id>v<n>  (LaTeXML rendering; not every paper has one)
- strip it to clean text (headings kept, maths as LaTeX, no bibliography)
- extract the bibliography; resolve explicit arXiv IDs and DOIs
- write work/input/<id>.md   (metadata + text: what the classifier reads)
        work/refs/<id>.json  (identifiers of the cited works, merged into the record later)

Everything under work/ is temporary and git-ignored: full text is never
committed or republished. The step is resumable: papers that already have an
input file are skipped.

Usage:  python -m pipeline.fulltext work/listing/YYYY-MM-DD.json [--ids a,b,c] [--limit N]
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString, Tag

from .affiliations import from_html
from .arxiv import WORK, Forbidden, fetch

# Characters of body text passed to the model. Longer papers keep the start
# (introduction, setup) and the end (results summary, conclusion).
MAX_BODY_CHARS = 60_000
HEAD_SHARE = 0.7

_ARXIV_NEW = re.compile(r"(?:arxiv[:.\s/]*|abs/|pdf/)(\d{4}\.\d{4,5})(?:v\d+)?", re.I)
_ARXIV_OLD = re.compile(r"(?:arxiv[:\s]*|abs/|pdf/)([a-z\-]+(?:\.[A-Z]{2})?/\d{7})", re.I)
_DOI = re.compile(r"\b(10\.\d{4,9}/[^\s\"<>,;]+)", re.I)
_BLOCK = {"p", "div", "section", "figure", "figcaption", "li", "tr", "table", "blockquote", "br", "dt", "dd"}
_HEADING = {"h1": "#", "h2": "##", "h3": "###", "h4": "####", "h5": "#####", "h6": "######"}


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def extract_references(soup: BeautifulSoup) -> list[dict]:
    """One entry per bibliography item: the explicit arXiv IDs and DOIs found in it.

    The citation text itself is not kept: it is the paper's own wording.
    """
    refs = []
    for item in soup.select("li.ltx_bibitem"):
        hrefs = " ".join(a.get("href", "") for a in item.find_all("a"))
        raw = _norm(item.get_text(" "))
        hay = raw + " " + hrefs
        arxiv_ids = sorted({m.lower() for m in _ARXIV_NEW.findall(hay)} | set(_ARXIV_OLD.findall(hay)))
        dois = sorted({d.rstrip(".)]}").lower() for d in _DOI.findall(hay) if not d.lower().startswith("10.48550/arxiv")})
        # A DataCite DOI of the form 10.48550/arXiv.<id> is an arXiv ID.
        for d in _DOI.findall(hay):
            m = re.match(r"10\.48550/arxiv\.(\d{4}\.\d{4,5})", d, re.I)
            if m and m.group(1) not in arxiv_ids:
                arxiv_ids.append(m.group(1))
        refs.append({"arxiv_ids": arxiv_ids, "dois": dois})
    return refs


def _render(node, out: list[str]) -> None:
    for child in node.children:
        if isinstance(child, NavigableString):
            out.append(str(child))
        elif isinstance(child, Tag):
            name = child.name
            if name == "math":
                out.append(f" ${child.get('alttext', '')}$ ")
            elif name in _HEADING:
                out.append(f"\n\n{_HEADING[name]} {_norm(child.get_text(' '))}\n\n")
            elif name in ("script", "style", "nav", "header", "footer", "button", "svg", "img", "annotation"):
                continue
            else:
                block = name in _BLOCK
                if block:
                    out.append("\n")
                _render(child, out)
                if block:
                    out.append("\n")


def html_to_text(html: bytes | str) -> tuple[str, list[dict]]:
    """Return (clean body text, references) from an arXiv LaTeXML page."""
    soup = BeautifulSoup(html, "lxml")
    refs = extract_references(soup)
    root = soup.select_one("article.ltx_document") or soup.body or soup
    # Not useful to the classifier, or republished elsewhere as metadata.
    for sel in (".ltx_bibliography", ".ltx_authors", ".ltx_page_footer", ".ltx_dates", ".ltx_role_footnote",
                ".ltx_note_outer", ".package-alerts", ".ltx_pagination"):
        for el in root.select(sel):
            el.decompose()
    out: list[str] = []
    _render(root, out)
    text = "".join(out)
    text = re.sub(r"[ \t\xa0]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text, refs


def truncate(text: str, limit: int = MAX_BODY_CHARS) -> tuple[str, bool]:
    if len(text) <= limit:
        return text, False
    head = int(limit * HEAD_SHARE)
    tail = limit - head
    return (
        text[:head]
        + f"\n\n[... {len(text) - limit} characters omitted from the middle of the paper ...]\n\n"
        + text[-tail:],
        True,
    )


def build_input(paper: dict, body: str | None, truncated: bool) -> str:
    """The single file the classifier reads for one paper."""
    lines = [
        f"arxiv_id: {paper['id']}",
        f"title: {paper['title']}",
        f"authors: {', '.join(paper['authors'])}",
        f"primary_category: {paper['primary_category']}",
        f"categories: {', '.join(paper['categories'])}",
        f"listing: {'cross-list' if paper['is_cross_list'] else 'new submission'}",
    ]
    if paper.get("comment"):
        lines.append(f"author_comment: {paper['comment']}")
    lines.append(f"source: {'fulltext' if body else 'abstract'}")
    if truncated:
        lines.append("note: the middle of the body was omitted for length")
    lines += ["", "## Abstract (from arXiv metadata)", "", paper["abstract"], ""]
    if body:
        lines += ["## Full text", "", body, ""]
    else:
        lines += ["(No HTML full text is available for this paper. Classify from the title and abstract only.)", ""]
    return "\n".join(lines)


def process(paper: dict, *, force: bool = False) -> dict:
    """Fetch and prepare one paper. Returns a small report row."""
    pid = paper["id"]
    in_path = WORK / "input" / f"{pid}.md"
    refs_path = WORK / "refs" / f"{pid}.json"
    if in_path.exists() and refs_path.exists() and not force:
        return {"id": pid, "skipped": True}
    in_path.parent.mkdir(parents=True, exist_ok=True)
    refs_path.parent.mkdir(parents=True, exist_ok=True)

    status, html = fetch(f"https://arxiv.org/html/{pid}v{paper['version']}")
    body, refs, full_chars, truncated = None, [], 0, False
    affiliations = None  # null: there was no HTML version to read
    if status == 200 and html:
        try:
            affiliations = from_html(html)  # html_to_text drops the author block
        except Exception:  # an odd author block must never cost the paper its summary
            affiliations = None
        text, refs = html_to_text(html)
        full_chars = len(text)
        # A conversion that failed badly leaves a stub page: fall back to abstract.
        if full_chars >= 3000:
            body, truncated = truncate(text)
    source = "fulltext" if body else "abstract"
    in_path.write_text(build_input(paper, body, truncated))
    refs_path.write_text(json.dumps(
        {"id": pid, "source": source, "fulltext_chars": full_chars if body else None,
         "truncated": truncated if body else None, "references": refs,
         "affiliations": affiliations},
        indent=1, ensure_ascii=False))
    return {
        "id": pid, "http": status, "source": source, "full_chars": full_chars,
        "input_chars": in_path.stat().st_size, "truncated": truncated,
        "refs": len(refs), "refs_resolved": sum(bool(r["arxiv_ids"] or r["dois"]) for r in refs),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("listing", type=Path)
    ap.add_argument("--ids", help="comma-separated subset of IDs")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--max-new", type=int,
                    help="stop after this many downloads; run the same command again for the next slice")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    papers = json.loads(args.listing.read_text())["papers"]
    if args.ids:
        wanted = set(args.ids.split(","))
        papers = [p for p in papers if p["id"] in wanted]
    if args.limit:
        papers = papers[: args.limit]

    report_path = WORK / "fetch_report.jsonl"
    new = left = 0
    for i, paper in enumerate(papers, 1):
        if args.max_new and new >= args.max_new:
            left = len(papers) - i + 1  # an upper bound: some of these may already be on disk
            break
        try:
            row = process(paper, force=args.force)
        except Forbidden:
            raise SystemExit("arXiv returned 403: stopping, do not retry until the cause is understood")
        except Exception as err:  # one bad paper must not stop the day
            row = {"id": paper["id"], "error": repr(err)}
        if not row.get("skipped"):
            new += 1
            with report_path.open("a") as report:
                report.write(json.dumps(row) + "\n")
        print(f"[{i}/{len(papers)}] {row}", flush=True)
    # The last line tells the caller whether another slice is needed.
    print(f"slice done: {new} downloaded, {left} left to check", flush=True)

if __name__ == "__main__":
    main()
