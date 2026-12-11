"""Check that every example paper in taxonomy.yaml exists on arXiv with that title.

Usage:  python -m pipeline.check_examples
Exit code 1 if an ID is missing or its title differs.
"""

from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET

from .arxiv import fetch
from .list_day import NS
from .schema import load_taxonomy


def _norm(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def main() -> int:
    wanted: dict[str, tuple[str, list[str]]] = {}
    for facet_name, facet in load_taxonomy()["facets"].items():
        for value in facet["values"]:
            ex = value.get("example")
            if ex:
                wanted.setdefault(ex["id"], (ex["title"], []))[1].append(f"{facet_name}/{value['id']}")

    found: dict[str, str] = {}
    ids = list(wanted)
    for start in range(0, len(ids), 50):
        chunk = ids[start : start + 50]
        status, body = fetch("https://export.arxiv.org/api/query?max_results=50&id_list=" + ",".join(chunk))
        if status != 200:
            print(f"API returned {status}")
            return 1
        for entry in ET.fromstring(body).findall("atom:entry", NS):
            m = re.search(r"abs/(.+?)(v\d+)?$", entry.findtext("atom:id", namespaces=NS) or "")
            if m:
                found[m.group(1)] = re.sub(r"\s+", " ", entry.findtext("atom:title", namespaces=NS) or "").strip()

    bad = 0
    for pid, (title, used_by) in wanted.items():
        actual = found.get(pid)
        if actual is None:
            bad += 1
            print(f"MISSING  {pid}  ({', '.join(used_by)})")
        elif _norm(actual) != _norm(title):
            bad += 1
            print(f"MISMATCH {pid}  ({', '.join(used_by)})\n   taxonomy: {title}\n   arXiv:    {actual}")
    print(f"{len(wanted) - bad} of {len(wanted)} example papers verified")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
