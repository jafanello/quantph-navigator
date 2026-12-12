import copy
import json

import pytest
from jsonschema import Draft202012Validator

from pipeline.fulltext import extract_references, html_to_text, truncate
from pipeline.list_day import parse_rss
from pipeline.schema import load_taxonomy, model_output_schema
from pipeline.validate import copied_text_errors, validate_record

TAXONOMY = load_taxonomy()


@pytest.fixture
def validator():
    return Draft202012Validator(model_output_schema(TAXONOMY))


@pytest.fixture
def good_record():
    return {
        "id": "2612.01234",
        "taxonomy_version": TAXONOMY["version"],
        "tags": {
            "regime": "fault-tolerant",
            "layer": "software",
            "nature": "theory",
            "research_area": ["error-correction"],
            "application_area": [],
            "impact_field": [],
        },
        "confidence": {"regime": "high", "layer": "high", "nature": "medium"},
        "summary": "A decoder for a family of codes is analysed. " * 4,
        "key_facts": {
            "main_claim": "The decoder reaches a higher threshold than matching.",
            "method": "Monte Carlo simulation under circuit-level noise.",
            "platform_or_code": None,
            "headline_numbers": [{"quantity": "threshold", "value": "0.8%", "section": "Results"}],
        },
        "keywords": ["decoder", "threshold", "circuit-level noise"],
        "builds_on": None,
    }


def test_good_record_passes(validator, good_record):
    assert validate_record(good_record, validator) == []


def test_out_of_list_single_tag_rejected(validator, good_record):
    bad = copy.deepcopy(good_record)
    bad["tags"]["regime"] = "post-nisq"
    assert any(e.startswith("tags/regime") for e in validate_record(bad, validator))


def test_out_of_list_multi_tag_rejected(validator, good_record):
    bad = copy.deepcopy(good_record)
    bad["tags"]["research_area"] = ["error-correction", "quantum-biology"]
    assert any(e.startswith("tags/research_area") for e in validate_record(bad, validator))


def test_missing_facet_and_extra_field_rejected(validator, good_record):
    bad = copy.deepcopy(good_record)
    del bad["tags"]["layer"]
    bad["rating"] = 5
    errors = validate_record(bad, validator)
    assert any("layer" in e for e in errors) and any("rating" in e for e in errors)


def test_wrong_taxonomy_version_rejected(validator, good_record):
    bad = copy.deepcopy(good_record)
    bad["taxonomy_version"] = "0.0.0"
    assert validate_record(bad, validator)


def test_id_must_match_file(validator, good_record):
    assert validate_record(good_record, validator, expected_id="2612.99999")


def test_every_single_facet_has_an_escape_value():
    escapes = {"not-applicable", "neither", "other"}
    for name, facet in TAXONOMY["facets"].items():
        if facet["type"] == "single":
            assert escapes & {v["id"] for v in facet["values"]}, name


RSS = b"""<?xml version='1.0' encoding='UTF-8'?>
<rss xmlns:arxiv="http://arxiv.org/schemas/atom" xmlns:dc="http://purl.org/dc/elements/1.1/" version="2.0">
<channel><pubDate>Fri, 11 Dec 2026 00:00:00 -0500</pubDate>
<item><title>A  new paper</title><description>arXiv:2612.00001v1 Announce Type: new
Abstract: First abstract.</description><category>quant-ph</category><category>cs.IT</category>
<arxiv:announce_type>new</arxiv:announce_type><dc:creator>A. One, B. Two</dc:creator></item>
<item><title>A cross-list</title><description>arXiv:2612.00002v1 Announce Type: cross
Abstract: Second abstract.</description><category>hep-th</category><category>quant-ph</category>
<arxiv:announce_type>cross</arxiv:announce_type><dc:creator>C. Three</dc:creator></item>
<item><title>A replacement</title><description>arXiv:2611.00003v2 Announce Type: replace
Abstract: Third.</description><category>quant-ph</category>
<arxiv:announce_type>replace</arxiv:announce_type><dc:creator>D. Four</dc:creator></item>
</channel></rss>"""


def test_parse_rss_keeps_new_and_cross_only():
    listing = parse_rss(RSS)
    assert listing["date"] == "2026-12-11"
    assert [p["id"] for p in listing["papers"]] == ["2612.00001", "2612.00002"]
    assert listing["counts"] == {"new": 1, "cross": 1, "replace": 1}
    new, cross = listing["papers"]
    assert new["title"] == "A new paper" and new["authors"] == ["A. One", "B. Two"]
    assert not new["is_cross_list"] and cross["is_cross_list"]
    assert cross["primary_category"] == "hep-th"


HTML = """<html><body><article class="ltx_document">
<h1 class="ltx_title">Title</h1><div class="ltx_authors">Secret Author</div>
<section class="ltx_section"><h2 class="ltx_title">1 Introduction</h2>
<div class="ltx_para"><p class="ltx_p">We use <math alttext="n=10"><mi>n</mi></math> qubits.</p></div></section>
<section class="ltx_bibliography"><ul>
<li class="ltx_bibitem">A. Author, Some paper, arXiv:2401.12345v2 (2024).</li>
<li class="ltx_bibitem">B. Author, Phys. Rev. X <a href="https://doi.org/10.1103/PhysRevX.1.011001">link</a>.</li>
<li class="ltx_bibitem">C. Author, old paper, arXiv:quant-ph/9508027.</li>
<li class="ltx_bibitem">D. Author, a book with no identifier.</li>
</ul></section></article></body></html>"""


def test_html_to_text_and_references():
    text, refs = html_to_text(HTML)
    assert "## 1 Introduction" in text and "$n=10$" in text
    assert "Secret Author" not in text and "Some paper" not in text
    assert refs[0]["arxiv_ids"] == ["2401.12345"]
    assert refs[1]["dois"] == ["10.1103/physrevx.1.011001"]
    assert refs[2]["arxiv_ids"] == ["quant-ph/9508027"]
    assert refs[3] == {"arxiv_ids": [], "dois": []}  # counted, but the citation text is not kept


def test_truncate_keeps_both_ends():
    text = "A" * 50_000 + "B" * 50_000
    short, cut = truncate(text, limit=10_000)
    assert cut and short.startswith("A") and short.endswith("B") and len(short) < 10_200
    assert truncate("short", limit=10_000) == ("short", False)


def test_record_schema_accepts_assembled_record_and_rejects_bad_tag(good_record):
    from pipeline.assemble import build_record
    from pipeline.schema import record_schema

    paper = {
        "id": "2612.01234", "version": 1, "title": "T", "authors": ["A. One"], "abstract": "An abstract.",
        "categories": ["quant-ph"], "primary_category": "quant-ph", "is_cross_list": False,
        "announced": "2026-12-11", "submitted": None, "license": None, "comment": None,
        "journal_ref": None, "doi": None,
    }
    refs = {"source": "fulltext", "fulltext_chars": 40000, "truncated": False,
            "references": [{"raw": "A ref", "arxiv_ids": ["2401.12345"], "dois": []}]}  # "raw": an old working file
    record = build_record(paper, good_record, refs, "claude-haiku-5-5", "low", "2026-12-11T03:30:00+00:00")
    validator = Draft202012Validator(record_schema(TAXONOMY))
    assert list(validator.iter_errors(record)) == []
    assert "fulltext" not in record and "text" not in record  # no full text is ever stored
    assert record["references"] == [{"arxiv_ids": ["2401.12345"], "dois": []}]  # and no citation text

    record["classification"]["tags"]["nature"] = "breakthrough"
    assert list(validator.iter_errors(record))


def test_stored_record_keeps_an_older_taxonomy_version(validator, good_record):
    from pipeline.schema import record_schema

    older = "1.0.0"
    assert older != TAXONOMY["version"]
    stale = copy.deepcopy(good_record)
    stale["taxonomy_version"] = older
    assert validate_record(stale, validator)  # new classifier output must carry the current version

    properties = record_schema(TAXONOMY)["properties"]["classification"]["properties"]
    stored = Draft202012Validator(properties["taxonomy_version"])
    assert list(stored.iter_errors(older)) == []  # a record already in the archive keeps its version
    assert list(stored.iter_errors("latest"))


def test_every_value_except_catch_alls_has_an_example():
    for name, facet in TAXONOMY["facets"].items():
        for v in facet["values"]:
            if v["id"] != "other":
                assert v.get("example") and v["example"]["id"] and v["example"]["title"], f"{name}/{v['id']}"


def test_generated_files_are_in_sync_with_taxonomy():
    from pipeline.schema import GENERATED

    for path, render in GENERATED.items():
        assert path.read_text() == render(TAXONOMY), f"run `python -m pipeline.schema --write` ({path.name} is stale)"


def test_example_record_in_docs_is_valid():
    from pipeline.schema import ROOT, record_schema

    record = json.loads((ROOT / "docs" / "example_record.json").read_text())
    assert list(Draft202012Validator(record_schema(TAXONOMY)).iter_errors(record)) == []


PAPER = """arxiv_id: 2612.00001
title: A very long title that a summary is allowed to repeat word for word without being flagged at all here

## Abstract (from arXiv metadata)

We show that for a broad class of these gates on $n$ target qubits, both the single-copy $T$-count and the
asymptotic $T$-count per copy under joint compilation scale as $\\Theta(n)$ at fixed small approximation error.

## Full text

The surface code threshold is reached with superconducting qubits in this experiment.
"""


def test_copied_clause_is_rejected_and_paraphrase_is_not():
    copied = {"id": "2612.00001", "summary": "Short.", "key_facts": {"main_claim": (
        "For a broad class of these gates on n target qubits, both the single-copy T-count and the asymptotic "
        "T-count per copy under joint compilation scale as Theta(n).")}}
    errors = copied_text_errors(copied, PAPER)
    assert len(errors) == 1 and errors[0].startswith("key_facts/main_claim: repeats")
    own = {"id": "2612.00001", "summary": (
        "The T-count of many controlled gates grows linearly with the number of target qubits, even when "
        "copies are compiled together. Superconducting qubits reach the surface code threshold."),
        "key_facts": {"main_claim": "Linear T-count scaling."}}
    assert copied_text_errors(own, PAPER) == []


def test_title_and_tags_are_not_checked_for_copying():
    record = {"id": "2612.00001", "tags": {"note": "x"}, "summary": (
        "A very long title that a summary is allowed to repeat word for word without being flagged at all here")}
    assert copied_text_errors(record, PAPER) == []
