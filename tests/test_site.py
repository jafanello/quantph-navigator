"""The site build: derived files, link tables, and nothing beyond metadata and our own text."""

import json

from pipeline.build_site import MAX_AUTHOR_PAPERS, build, link_tables, sort_key, trends
from pipeline.schema import load_taxonomy

TAXONOMY = load_taxonomy()
NOW = "2026-12-11T17:00:00+00:00"
SECRET_REFERENCE = "[1] A. Author (2020) A reference string copied from the paper's bibliography."


def record(pid, announced="2026-12-10", authors=("Ada Example",), cross=False, refs=(), research=("quantum-algorithms",)):
    return {
        "schema_version": 1, "id": pid, "version": 1, "title": f"Title of {pid}", "authors": list(authors),
        "abstract": f"Abstract of {pid}.", "categories": ["quant-ph"], "primary_category": "quant-ph",
        "is_cross_list": cross, "announced": announced, "submitted": "2026-12-08T18:00:00Z", "license": None,
        "comment": None, "journal_ref": None, "doi": None, "source": "fulltext", "fulltext_chars": 1000,
        "truncated": False,
        "classification": {
            "taxonomy_version": TAXONOMY["version"], "model": "claude-haiku-5-5", "effort": "low",
            "classified_at": NOW,
            "tags": {"regime": "nisq", "layer": "software", "nature": "theory", "research_area": list(research),
                     "application_area": [], "impact_field": []},
            "confidence": {"regime": "high", "layer": "high", "nature": "high"},
            "summary": f"Summary of {pid}.",
            "key_facts": {"main_claim": "A claim.", "method": "A method.", "platform_or_code": None,
                          "headline_numbers": []},
            "keywords": ["keyword"], "builds_on": None,
        },
        "references": [{"raw": SECRET_REFERENCE, "arxiv_ids": list(ids), "dois": list(dois)} for ids, dois in refs],
    }


def sample():
    return [
        record("2612.00001", "2026-12-09", authors=("Ada Example", "Bo Sample")),
        record("2612.00002", "2026-12-10", authors=("Ada Example",),
               refs=[(["2612.00001v2"], []), (["2401.12345"], []), ([], ["10.1000/xyz"]), (["2612.00002"], [])]),
        record("2612.00003", "2026-12-10", authors=("Cy Other",), cross=True, refs=[(["2612.00001"], [])],
               research=("error-correction", "quantum-algorithms")),
    ]


def test_link_tables_resolve_citations_inside_the_archive():
    cites, cited_by, by_author = link_tables(sample())
    assert cites["2612.00002"] == {"archive": ["2612.00001"], "arxiv": ["2401.12345"], "dois": ["10.1000/xyz"], "n": 4}
    assert cited_by == {"2612.00001": ["2612.00003", "2612.00002"]}  # newest first
    assert by_author["Ada Example"] == ["2612.00002", "2612.00001"]
    assert "2612.00002" not in cites["2612.00002"]["archive"]  # a paper never cites itself


def test_new_submissions_come_before_cross_lists():
    day = sorted([record("2612.00009", cross=True), record("2612.00010"), record("2612.00002")], key=sort_key)
    assert [r["id"] for r in day] == ["2612.00002", "2612.00010", "2612.00009"]


def test_trends_count_every_tag_per_day():
    records = sample()
    by_day = {"2026-12-09": records[:1], "2026-12-10": records[1:]}
    result = trends(by_day, TAXONOMY)
    assert result["days"] == ["2026-12-09", "2026-12-10"] and result["totals"] == [1, 2]
    assert result["facets"]["research_area"]["quantum-algorithms"] == [1, 2]
    assert result["facets"]["research_area"]["error-correction"] == [0, 1]
    assert result["facets"]["regime"]["nisq"] == [1, 2]


def test_build_writes_the_derived_files(tmp_path):
    coverage = tmp_path / "coverage"
    coverage.mkdir()
    (coverage / "2026-12-10.json").write_text(json.dumps(
        {"date": "2026-12-10", "listed": 2, "valid": 2, "coverage": 1.0, "fulltext": 2, "failures": [],
         "model": "claude-haiku-5-5", "run_at": NOW}))
    out = tmp_path / "site"
    meta = build(sample(), coverage, TAXONOMY, out, NOW, "owner/repo")

    assert meta["days"] == [{"date": "2026-12-09", "n": 1, "cross": 0}, {"date": "2026-12-10", "n": 2, "cross": 1}]
    assert meta["months"] == ["2026-12"] and meta["repo"] == "owner/repo" and meta["build"] == NOW
    data = out / "data"
    day = json.loads((data / "day" / "2026-12-10.json").read_text())
    assert [p["id"] for p in day["papers"]] == ["2612.00002", "2612.00003"]
    links = json.loads((data / "day" / "2026-12-10.x.json").read_text())
    assert links["papers"]["2612.00002"]["by_author"] == {"Ada Example": ["2612.00001"]}
    assert links["titles"]["2612.00001"] == ["Title of 2612.00001", "2026-12-09"]
    assert json.loads((data / "ids" / "2612.json").read_text())["2612.00003"] == "2026-12-10"
    rows = json.loads((data / "search" / "2026-12.json").read_text())
    assert {r["id"] for r in rows} == {"2612.00001", "2612.00002", "2612.00003"}
    status = json.loads((data / "status.json").read_text())
    assert status["papers"] == 3 and status["runs"][0]["date"] == "2026-12-10"
    assert status["models"] == {"claude-haiku-5-5 / effort low": 3}


def test_build_is_reproducible_and_keeps_reference_text_out(tmp_path):
    coverage = tmp_path / "coverage"
    coverage.mkdir()
    first, second = tmp_path / "a", tmp_path / "b"
    build(sample(), coverage, TAXONOMY, first, NOW, "owner/repo")
    build(list(reversed(sample())), coverage, TAXONOMY, second, NOW, "owner/repo")
    files = sorted(p.relative_to(first) for p in (first / "data").rglob("*.json"))
    assert files == sorted(p.relative_to(second) for p in (second / "data").rglob("*.json"))
    for rel in files:
        text = (first / rel).read_text()
        assert text == (second / rel).read_text(), rel
        assert "reference string copied" not in text and "fulltext_chars" not in text, rel


def test_rebuild_removes_stale_files_without_deleting_the_folder(tmp_path):
    coverage = tmp_path / "coverage"
    coverage.mkdir()
    out = tmp_path / "site"
    build(sample(), coverage, TAXONOMY, out, NOW, "")
    stale = out / "data" / "day" / "2020-01-01.json"
    stale.write_text("{}")
    (out / "data" / "old" / "deep").mkdir(parents=True)
    (out / "data" / "old" / "deep" / "x.json").write_text("{}")
    folder = (out / "data").stat().st_ino
    build(sample(), coverage, TAXONOMY, out, NOW, "")
    assert not stale.exists() and not (out / "data" / "old").exists()
    assert (out / "data" / "meta.json").exists() and (out / "data").stat().st_ino == folder


def test_author_lists_are_capped(tmp_path):
    many = [record(f"2612.{i:05d}", authors=("Ada Example",)) for i in range(MAX_AUTHOR_PAPERS + 5)]
    coverage = tmp_path / "coverage"
    coverage.mkdir()
    build(many, coverage, TAXONOMY, tmp_path / "site", NOW, "")
    links = json.loads((tmp_path / "site" / "data" / "day" / "2026-12-10.x.json").read_text())
    assert len(links["papers"]["2612.00000"]["by_author"]["Ada Example"]) == MAX_AUTHOR_PAPERS
