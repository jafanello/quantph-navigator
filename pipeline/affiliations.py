"""Author affiliations from a paper's arXiv HTML version.

arXiv's own metadata (listing page, API) carries no affiliations, so the only
source is the author block of the LaTeXML rendering at arxiv.org/html/<id>v<n>.
Only what that block marks explicitly as an affiliation (or as an address, the
older LaTeX command for the same thing) is kept, copied as written with only
the white space tidied. Nothing is guessed: free text next to a name that the
markup does not label is ignored, and an affiliation is tied to an author only
through the markup. E-mail addresses and the rest of the block are never kept.

The daily run gets the affiliations from pipeline/fulltext.py, which already
downloads the page. This module also backfills papers published before that:

  python -m pipeline.affiliations fetch [--records data/papers] [--max-new N]
      download each record's HTML (15 s apart, resumable) and keep only the
      author block, without e-mail addresses, under WORK/authors/<id>.html
  python -m pipeline.affiliations apply [--records data/papers]
      write the extracted affiliations into the records

A record's ``affiliations`` is a list of {"name", "affiliations"} entries, one
per author entry of the HTML that carries at least one affiliation; ``[]`` when
the HTML marks none; ``null`` when there is no HTML version to read.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup, Tag

from .arxiv import WORK, Forbidden, fetch

AFFILIATION_ROLES = (".ltx_contact.ltx_role_affiliation", ".ltx_contact.ltx_role_address")
FRAGMENTS = WORK / "authors"
_EMAIL = re.compile(r"\S*@\S*")
# Notes that some LaTeX sources put under \\affiliation although they are not one.
_NOTE = re.compile(r"^\W*(?:these authors|equal(?:ly)? contribut|corresponding author|e-?mail\b|orcid\b)|"
                   r"contributed equally|to whom (?:any )?correspondence", re.I)
# An ORCID iD, or a trailing "Correspondence:" or "E-mail:" label, is not part of the affiliation.
_TAIL = re.compile(r"\s*\bORCID\s*:?\s*[\dX-]{15,}|\s+(?:correspondence|e-?mail)\s*:\s*$", re.I)
MAX_LEN = 400  # an "affiliation" longer than this is a conversion accident, not an affiliation


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def author_block(soup: BeautifulSoup) -> Tag | None:
    """The document's author block, with e-mail addresses removed."""
    root = soup.select_one("article.ltx_document .ltx_authors") or soup.select_one(".ltx_authors")
    if root is None:
        return None
    for el in root.select(".ltx_contact.ltx_role_email, a[href^='mailto:']"):
        el.decompose()
    return root


def _name(creator: Tag) -> str:
    """The person name as written, without footnote marks and without lines after a break."""
    person = creator.select_one(".ltx_personname")
    if person is None:
        return ""
    person = BeautifulSoup(str(person), "lxml").select_one(".ltx_personname")
    for el in person.select(".ltx_note, .ltx_author_notes, sup, .ltx_ERROR, .ltx_contact"):
        el.decompose()
    for br in person.select("br, .ltx_break"):
        for sib in list(br.next_siblings):
            sib.extract()
        br.decompose()
    # An address written into the name itself is removed, as the e-mail entries are.
    return _norm(_EMAIL.sub(" ", person.get_text(" "))).strip(" ,;()[]<>")


def extract_affiliations(block: Tag | None) -> list[dict]:
    """[{"name": ..., "affiliations": [...]}, ...] from an author block; [] when none is marked."""
    if block is None:
        return []
    out = []
    for creator in block.select(".ltx_creator.ltx_role_author"):
        affs: list[str] = []
        for el in creator.select(", ".join(AFFILIATION_ROLES)):
            el = BeautifulSoup(str(el), "lxml").select_one(".ltx_contact")
            for label in el.select(".ltx_contact_name"):
                label.decompose()
            text = _norm(_TAIL.sub(" ", _norm(el.get_text(" ")))).strip(" ,;")
            if (re.search(r"[^\W\d_]", text) and len(text) <= MAX_LEN and "@" not in text
                    and not _NOTE.search(text) and text not in affs):
                affs.append(text)
        name = _name(creator)
        if affs and name:
            out.append({"name": name, "affiliations": affs})
    return out


def from_html(html: bytes | str) -> list[dict]:
    return extract_affiliations(author_block(BeautifulSoup(html, "lxml")))


# ---------- grouping for the site (derived; the records keep the text as written) ----------

_UNIVERSITY = re.compile(r"\buniv(?:ersi[tdà]|\.|\b)|\buniwersytet|hochschule|\bETH\b|\bEPFL\b", re.I)
_ACADEMY = re.compile(r"academ|akadem", re.I)
_INSTITUTE = re.compile(r"institut|istituto|instituto|academ|akadem|laborator|polytechn|politecn|\bcollege\b|"
                        r"[ée]cole|\bcnrs\b", re.I)
_ORG = re.compile(r"\bcentre\b|\bcenter\b|\bcorporation\b|\binc\b|\bltd\b|\bgmbh\b", re.I)
# University systems whose campuses are told apart by the next part: "University of California, Berkeley".
_LEGAL = re.compile(r"^(?:inc|ltd|llc|gmbh|ag|sa|bv|plc|corp|co)\.?$", re.I)
# A leading footnote mark or label: "†", "*", "(a)", "1)".
_LABEL = re.compile(r"^(?:[^\w(]+|\(\s*\w{1,3}\s*\)\s*|\w{1,3}\)\s*)+")
# "Present address: Pasqal, ..." names Pasqal.
_ADDRESS = re.compile(r"^\W*(?:present|current|permanent)\s+address\s*:\s*|^\W*also\s+(?:at|with)\s+", re.I)
_SYSTEM = re.compile(r"^university of (?:california|colorado|maryland|texas|illinois|massachusetts|wisconsin|"
                     r"hawai.?i|north carolina|missouri|nebraska|tennessee)$", re.I)
_UNIT = re.compile(r"^(?:the\s+)?(?:departa?ment|d[ée]partement|dipartimento|dept\b|school|escuela|faculty|facultad|"
                   r"faculdade|facult[ée]|fakult|fachbereich|abteilung|division|chair|group|section|unit|program|"
                   r"graduate|key lab)", re.I)
# A street or campus part ("Rua da Universidade", "Avenida Universidad 330") never names the institution.
_STREET = re.compile(r"^(?:rua|avenida|av\.|calle|carrer|via|viale|rue|ciudad universitaria|campus)\b", re.I)
_SUFFIX = {"jr", "sr", "ii", "iii", "iv"}


def institution(affiliation: str) -> str:
    """The comma-separated part of an affiliation that names the institution, as written.

    A university wins over everything else; then an academy; then an institute,
    laboratory or college; then a research centre or company; then the first part
    that is not a sub-unit (department, school, faculty..., in several languages), not a
    street and holds no digits.
    "Department of Physics, University of Kansas, Lawrence, KS 66045, USA" gives
    "University of Kansas". A campus of a university system stays with it ("University of
    California, Berkeley"). The part is used to group papers; it is never rewritten.
    """
    parts: list[str] = []
    for raw in re.split(r"[,;]", affiliation):
        p = _LABEL.sub("", _ADDRESS.sub("", raw.strip()))  # a leading mark or label is not part of the name
        if not p:
            continue
        if _LEGAL.match(p):
            # "QuantufAi, Inc." stays one name, however it is spaced; a legal form alone never names one
            m = re.search(re.escape(parts[-1]) + r"\s*,\s*" + re.escape(p), affiliation) if parts else None
            if m:
                parts[-1] = m.group(0)
            continue
        if not _STREET.match(p):
            parts.append(p)
    if not parts:
        return affiliation.strip()
    for test in (lambda p: _UNIVERSITY.search(p),
                 lambda p: _ACADEMY.search(p) and not _UNIT.match(p),
                 lambda p: _INSTITUTE.search(p) and not _UNIT.match(p),
                 lambda p: _ORG.search(p) and not _UNIT.match(p)):
        for i, p in enumerate(parts):
            if test(p):
                campus = parts[i + 1] if i + 1 < len(parts) else ""
                joined = f"{p}, {campus}"
                if _SYSTEM.match(p) and campus and not re.search(r"\d", campus) and joined in affiliation:
                    return joined
                return p
    for p in parts[:-1] if len(parts) > 1 else parts:
        if not _UNIT.match(p) and not re.search(r"\d", p):
            return p
    return parts[0]


def _tokens(name: str) -> list[str]:
    from unicodedata import category, normalize
    plain = "".join(c for c in normalize("NFD", name) if category(c) != "Mn").lower()
    return [t for t in re.split(r"[^a-z]+", plain) if t and t not in _SUFFIX]


_NAME_SPLIT = re.compile(r",|;|&|\band\b")


def match_authors(authors: list[str], entries: list[dict]) -> list[list[int] | None]:
    """For each arXiv author, the index of the one HTML entry that names them, or None.

    An HTML entry can hold several names that share its affiliations ("A, B and C"),
    so each entry is split into single names. The arXiv metadata and the HTML can spell
    a name differently ("Miguel Angel" and "Miguel A."), so a name stands for an author
    when it holds the author's surname and the author's first name, or the initial of it
    written as an initial on either side. Two different full first names never match
    ("Wei" is not "Wen"). An author who fits no name, or more than one, gets None, and
    so does every author when several of them fit the same name: nothing is attached
    on a guess.
    """
    names: list[tuple[int, list[str]]] = []  # (entry index, tokens of one name in it)
    for i, entry in enumerate(entries):
        for piece in _NAME_SPLIT.split(entry["name"]):
            tok = _tokens(piece)
            if tok:
                names.append((i, tok))
    hits_of: list[list[int]] = []
    for author in authors:
        tok = _tokens(author)
        if not tok:
            hits_of.append([])
            continue
        surname, first = tok[-1], tok[0]

        def fits(nt: list[str]) -> bool:
            if surname not in nt:
                return False
            if len(tok) == 1:
                return True
            return any(t != surname and (t == first or (len(t) == 1 and t == first[0]) or (len(first) == 1 and t[0] == first))
                       for t in nt)
        hits_of.append([k for k, (_, nt) in enumerate(names) if fits(nt)])
    claims: dict[int, int] = {}
    for hits in hits_of:
        if len(hits) == 1:
            claims[hits[0]] = claims.get(hits[0], 0) + 1
    return [[names[h[0]][0]] if len(h) == 1 and claims[h[0]] == 1 else None for h in hits_of]


def site_affiliations(rec: dict) -> dict | None:
    """What the site shows: the affiliations as written, their institution part, and who has which.

    None when there is nothing to show because no HTML was read; {} when the HTML marks no
    affiliation. Otherwise {"list": [affiliation, ...], "inst": [institution of each],
    "by": [indices into list, or None, per arXiv author]}.
    """
    entries = rec.get("affiliations")
    if entries is None:
        return None
    if not entries:
        return {}
    texts: list[str] = []
    for e in entries:
        texts += [a for a in e["affiliations"] if a not in texts]
    by = []
    for hits in match_authors(rec["authors"], entries):
        by.append(None if hits is None else [texts.index(a) for a in entries[hits[0]]["affiliations"]])
    return {"list": texts, "inst": [institution(t) for t in texts], "by": by}


# ---------- backfill ----------

def _records(folder: Path) -> list[Path]:
    return sorted(folder.rglob("*.json"))


def fetch_fragments(records: Path, max_new: int | None = None) -> tuple[int, int]:
    """Download the author block of every record that has none on disk yet. Returns (new, left)."""
    FRAGMENTS.mkdir(parents=True, exist_ok=True)
    paths = _records(records)
    new = 0
    for i, path in enumerate(paths, 1):
        rec = json.loads(path.read_text())
        pid = rec["id"]
        done = [FRAGMENTS / f"{pid}.html", FRAGMENTS / f"{pid}.none"]
        if any(p.exists() for p in done):
            continue
        if max_new and new >= max_new:
            return new, sum(1 for p in paths[i - 1:] if not any(
                (FRAGMENTS / f"{json.loads(p.read_text())['id']}{s}").exists() for s in (".html", ".none")))
        try:
            status, html = fetch(f"https://arxiv.org/html/{pid}v{rec['version']}")
        except Forbidden:
            raise SystemExit("arXiv returned 403: stopping, do not retry until the cause is understood")
        except Exception as err:  # one bad paper must not stop the backfill; it is retried on the next call
            print(f"[{i}/{len(paths)}] {pid} error {err!r}", flush=True)
            new += 1
            continue
        new += 1
        block = author_block(BeautifulSoup(html, "lxml")) if status == 200 and html else None
        if status == 200 and html:
            (FRAGMENTS / f"{pid}.html").write_text(str(block) if block is not None else "")
        else:
            (FRAGMENTS / f"{pid}.none").write_text(str(status))
        print(f"[{i}/{len(paths)}] {pid} http {status} block {block is not None}", flush=True)
    return new, 0


def apply(records: Path) -> dict:
    """Write ``affiliations`` into each record that has a downloaded fragment."""
    counts = {"with": 0, "empty": 0, "no_html": 0, "not_fetched": 0}
    for path in _records(records):
        rec = json.loads(path.read_text())
        frag, none = FRAGMENTS / f"{rec['id']}.html", FRAGMENTS / f"{rec['id']}.none"
        if frag.exists():
            text = frag.read_text()
            value = extract_affiliations(BeautifulSoup(text, "lxml").select_one(".ltx_authors")) if text else []
        elif none.exists():
            value = None
        else:
            counts["not_fetched"] += 1
            continue
        counts["with" if value else "empty" if value == [] else "no_html"] += 1
        if rec.get("affiliations", "missing") != value:
            rec = _insert(rec, value)
            path.write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n")
    return counts


def _insert(rec: dict, value) -> dict:
    """Put ``affiliations`` right after ``authors``, where assemble.py puts it."""
    out = {}
    for k, v in rec.items():
        if k == "affiliations":
            continue
        out[k] = v
        if k == "authors":
            out["affiliations"] = value
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=["fetch", "apply"])
    ap.add_argument("--records", type=Path, default=Path(__file__).resolve().parent.parent / "data" / "papers")
    ap.add_argument("--max-new", type=int, help="stop after this many downloads; run again for the next slice")
    args = ap.parse_args()
    if args.command == "fetch":
        new, left = fetch_fragments(args.records, args.max_new)
        print(f"slice done: {new} downloaded, {left} left", flush=True)
    else:
        print(json.dumps(apply(args.records)))


if __name__ == "__main__":
    main()
