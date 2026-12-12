"""The site build: derived files, link tables, and nothing beyond metadata and our own text."""

import json

from pipeline.build_site import MAX_AUTHOR_PAPERS, build, link_tables, sort_key, trends
from pipeline.schema import load_taxonomy

TAXONOMY = load_taxonomy()
NOW = "2026-12-11T17:00:00+00:00"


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
        "references": [{"arxiv_ids": list(ids), "dois": list(dois)} for ids, dois in refs],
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
        assert "fulltext_chars" not in text, rel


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


# ---------- affiliations on the site ----------

from pipeline.affiliations import institution, match_authors, site_affiliations  # noqa: E402


def test_institution_is_a_part_of_the_affiliation_as_written():
    cases = {
        "Department of Physics and Astronomy, University of Kansas, Lawrence, KS 66045, USA": "University of Kansas",
        "Center for Theoretical Physics of the Universe, Institute for Basic Science, Daejeon 34126, South Korea":
            "Institute for Basic Science",
        "IBM Quantum, IBM T.J. Watson Research Center, Yorktown Heights, NY 10598, USA": "IBM T.J. Watson Research Center",
        "Department of Physics, University of California, Berkeley, CA 94720, USA": "University of California, Berkeley",
        "University of California, CA 94720, USA": "University of California",
        "School of Natural Sciences, Seoultech, Seoul 01811, South Korea": "Seoultech",
        "QuTech, Delft University of Technology, P.O. Box 5046, 2600 GA Delft, The Netherlands":
            "Delft University of Technology",
        "Google Quantum AI, Santa Barbara, CA 93111, USA": "Google Quantum AI",
        "Max-Planck-Institut für Quantenoptik, Hans-Kopfermann-Str. 1, 85748 Garching, Germany":
            "Max-Planck-Institut für Quantenoptik",
        "Univ. Grenoble Alpes, CNRS, Grenoble INP, Institut Néel, 38000 Grenoble, France": "Univ. Grenoble Alpes",
        "University of Oxford": "University of Oxford",
        "QuantufAi, Inc.": "QuantufAi, Inc.",
        "† University of California, Los Angeles": "University of California, Los Angeles",
        "Institute of Physics, Chinese Academy of Sciences, Beijing 100190, China": "Chinese Academy of Sciences",
        "Foo,Inc.": "Foo,Inc.",
        "Corp., Foo Labs": "Foo Labs",
        "(a) Univ. of X, City": "Univ. of X",
        "a) Example Institute; 1) Other University": "Other University",
    }
    for text, expected in cases.items():
        assert institution(text) == expected, text
        assert expected in text  # always a piece of the original, never rewritten


def test_authors_are_matched_to_html_entries_only_when_unambiguous():
    entries = [
        {"name": "Miguel A. Soto Alcaraz", "affiliations": ["A"]},
        {"name": "Y. Wang", "affiliations": ["B"]},
        {"name": "Z. Wang", "affiliations": ["C"]},
        {"name": "Zihe Zhou, Chun Hei Michael Shiu", "affiliations": ["D"]},
        {"name": "Y. Wong", "affiliations": ["E"]},
        {"name": "Yan Wong", "affiliations": ["F"]},
        {"name": "W. Zhang", "affiliations": ["G"]},
        {"name": "Wei Li", "affiliations": ["H"]},
    ]
    authors = ["Miguel Angel Soto Alcaraz", "Yu Wang", "Zhen Wang", "Zihe Zhou", "Chun Hei Michael Shiu",
               "Yi Wong", "Nobody Here", "Ana Wang", "Wei Zhang", "Wen Zhang", "Wen Li"]
    # Yi Wong: "Y. Wong" by initial, never "Yan Wong". Wei and Wen Zhang both claim the single-name entry
    # "W. Zhang", so neither gets it. Wen Li is not Wei Li.
    assert match_authors(authors, entries) == [[0], [1], [2], [3], [3], [4], None, None, None, None, None]


def test_one_name_in_a_shared_entry_goes_to_one_author_only():
    entries = [{"name": "Wei Zhang; Li Si and Ann Lee", "affiliations": ["A"]}]
    assert match_authors(["W Zhang", "Wei Zhang", "Li Si", "Ann Lee"], entries) == [None, None, [0], [0]]


def test_no_email_reaches_a_name():
    from bs4 import BeautifulSoup
    from pipeline.affiliations import extract_affiliations
    html = ('<div class="ltx_authors"><span class="ltx_creator ltx_role_author"><span class="ltx_personname">'
            'John Doe (jdoe@x.org)</span><span class="ltx_contact ltx_role_affiliation">Lab, Town</span></span></div>')
    assert extract_affiliations(BeautifulSoup(html, "lxml").select_one(".ltx_authors")) == [
        {"name": "John Doe", "affiliations": ["Lab, Town"]}]


def test_notes_marked_as_affiliations_are_dropped():
    from bs4 import BeautifulSoup
    from pipeline.affiliations import extract_affiliations
    contact = '<span class="ltx_contact ltx_role_affiliation">{}</span>'
    html = ('<div class="ltx_authors"><span class="ltx_creator ltx_role_author"><span class="ltx_personname">Ada Example</span>'
            + "".join(contact.format(t) for t in ("Equal contributions.", "* These authors contributed equally",
                                                  "Corresponding author", "Lab, Town",
                                                  "A and B contributed equally to this work.",
                                                  "∗ Author to whom any correspondence should be addressed.",
                                                  "E-Mail:", "ORCID: 0000-0002-1825-0097", "[",
                                                  "Centre Z, Town ORCID: 0000-0002-1825-009X",
                                                  "University Q Correspondence:")) + "</span></div>")
    assert extract_affiliations(BeautifulSoup(html, "lxml").select_one(".ltx_authors")) == [
        {"name": "Ada Example", "affiliations": ["Lab, Town", "Centre Z, Town", "University Q"]}]


def test_departments_and_streets_in_other_languages_are_not_the_institution():
    assert institution("Departamento de Física, Universidade Federal do Paraná, 81531-980 Curitiba, PR, Brazil") \
        == "Universidade Federal do Paraná"
    assert institution("Instituto de Física, Universidad Técnica Federico Santa María, Valparaíso, Chile") \
        == "Universidad Técnica Federico Santa María"
    assert institution("Quantum Center, ETH Zürich, 8093 Zürich, Switzerland") == "ETH Zürich"
    assert institution("INESC TEC, Rua da Universidade, 4710-057 Braga, Portugal") == "INESC TEC"


def test_an_address_label_is_not_the_institution():
    assert institution("Present address: Pasqal, 24 rue Emile Baudot - 91120 Palaiseau, France") == "Pasqal"
    assert institution("Current address: Sony EUTDC, Trento, Italy") == "Sony EUTDC"


def test_site_affiliations_keep_the_text_and_say_who_has_which():
    rec = record("2612.00001", authors=("Ada Example", "Bo Sample", "Cy Other"))
    assert site_affiliations(rec) is None  # older record, never read
    rec["affiliations"] = None
    assert site_affiliations(rec) is None  # no HTML version
    rec["affiliations"] = []
    assert site_affiliations(rec) == {}  # HTML read, nothing marked
    rec["affiliations"] = [
        {"name": "A. Example", "affiliations": ["Dept. of Physics, University of X, City", "Lab Y, Town 1"]},
        {"name": "Bo Sample", "affiliations": ["Lab Y, Town 1"]},
    ]
    assert site_affiliations(rec) == {
        "list": ["Dept. of Physics, University of X, City", "Lab Y, Town 1"],
        "inst": ["University of X", "Lab Y"],
        "by": [[0, 1], [1], None],
    }


def test_build_puts_affiliations_in_day_files_and_search_rows(tmp_path):
    records = sample()
    records[0]["affiliations"] = [{"name": "Ada Example", "affiliations": ["University of X, City"]}]
    records[1]["affiliations"] = []
    coverage = tmp_path / "coverage"
    coverage.mkdir()
    build(records, coverage, TAXONOMY, tmp_path / "site", NOW, "")
    data = tmp_path / "site" / "data"
    day = json.loads((data / "day" / "2026-12-09.json").read_text())
    assert day["papers"][0]["aff"] == {"list": ["University of X, City"], "inst": ["University of X"], "by": [[0], None]}
    rows = {r["id"]: r for r in json.loads((data / "search" / "2026-12.json").read_text())}
    assert rows["2612.00001"]["f"] == day["papers"][0]["aff"]
    assert rows["2612.00002"]["f"] == {} and rows["2612.00003"]["f"] is None
    people = {r["id"]: r for r in json.loads((data / "people" / "2026-12.json").read_text())}
    assert people["2612.00001"] == {k: rows["2612.00001"][k] for k in ("id", "d", "t", "a", "f", "g", "x")}
