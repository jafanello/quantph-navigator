import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from pipeline import fulltext
from pipeline.affiliations import from_html
from pipeline.assemble import build_record
from pipeline.schema import ROOT, load_taxonomy, record_schema

TAXONOMY = load_taxonomy()


def _creator(name, contacts):
    return (
        f'<span class="ltx_creator ltx_role_author"><span class="ltx_personname">{name}</span>'
        f'<span class="ltx_author_notes"><span class="ltx_author_notes_content">{contacts}</span></span></span>'
    )


def _contact(role, text):
    return f'<span class="ltx_contact ltx_role_{role}"><span class="ltx_contact_name">{role.title()}: </span>{text}</span>'


EMAIL = '<span class="ltx_contact ltx_role_email"><span class="ltx_contact_name">Email: </span><a href="mailto:a@x.org">a@x.org</a></span>'


def _page(*creators, body="<p>Text.</p>"):
    return (
        '<html><body><article class="ltx_document"><div class="ltx_authors">'
        + "".join(creators) + "</div>" + body + "</article></body></html>"
    )


def test_two_affiliations_and_address_and_no_email():
    html = _page(
        _creator("A. Author", EMAIL + _contact("affiliation", "Department of Physics,\n  Example University, City 12345, Country")
                 + _contact("affiliation", "Institute of Testing, Town")),
        _creator("B. Author", EMAIL + _contact("address", "Old Style Address, Somewhere")),
    )
    out = from_html(html)
    assert out == [
        {"name": "A. Author", "affiliations": ["Department of Physics, Example University, City 12345, Country",
                                                "Institute of Testing, Town"]},
        {"name": "B. Author", "affiliations": ["Old Style Address, Somewhere"]},
    ]
    dumped = json.dumps(out)
    assert "@" not in dumped and "mailto" not in dumped


def test_creator_with_empty_affiliation_is_dropped():
    html = _page(
        _creator("A. Author", EMAIL + _contact("affiliation", "   ")),
        _creator("B. Author", _contact("affiliation", "Some Lab")),
    )
    assert from_html(html) == [{"name": "B. Author", "affiliations": ["Some Lab"]}]


def test_page_without_author_block_gives_empty_list():
    html = '<html><body><article class="ltx_document"><p>No authors here.</p></article></body></html>'
    assert from_html(html) == []


def test_only_white_space_is_changed():
    text = "Dept.   of  Physics,\n\tUniv. of X (a.k.a. Y); 3rd Floor, Zürich"
    out = from_html(_page(_creator("A. Author", _contact("affiliation", text))))
    assert out[0]["affiliations"] == ["Dept. of Physics, Univ. of X (a.k.a. Y); 3rd Floor, Zürich"]


def _paper(pid="2612.00001"):
    return {
        "id": pid, "version": 1, "title": "T", "authors": ["A. Author"], "abstract": "An abstract.",
        "categories": ["quant-ph"], "primary_category": "quant-ph", "is_cross_list": False,
        "announced": "2026-12-11", "submitted": None, "license": None, "comment": None,
        "journal_ref": None, "doi": None,
    }


@pytest.fixture
def work(tmp_path, monkeypatch):
    monkeypatch.setattr(fulltext, "WORK", tmp_path)
    return tmp_path


def test_process_writes_affiliations_to_refs(work, monkeypatch):
    html = _page(_creator("A. Author", EMAIL + _contact("affiliation", "Example University")))
    monkeypatch.setattr(fulltext, "fetch", lambda url: (200, html))
    fulltext.process(_paper())
    refs = json.loads((work / "refs" / "2612.00001.json").read_text())
    assert refs["affiliations"] == [{"name": "A. Author", "affiliations": ["Example University"]}]
    assert refs["source"] == "abstract"  # the stub page is too short to be read as full text
    assert "a@x.org" not in json.dumps(refs)


def test_process_writes_null_without_html(work, monkeypatch):
    monkeypatch.setattr(fulltext, "fetch", lambda url: (404, b""))
    fulltext.process(_paper())
    refs = json.loads((work / "refs" / "2612.00001.json").read_text())
    assert "affiliations" in refs and refs["affiliations"] is None


@pytest.fixture
def model_out():
    return {
        "id": "2612.00001", "taxonomy_version": TAXONOMY["version"],
        "tags": {"regime": "fault-tolerant", "layer": "software", "nature": "theory",
                 "research_area": ["error-correction"], "application_area": [], "impact_field": []},
        "confidence": {"regime": "high", "layer": "high", "nature": "medium"},
        "summary": "A decoder for a family of codes is analysed. " * 4,
        "key_facts": {"main_claim": "The decoder reaches a higher threshold than matching.",
                      "method": "Monte Carlo simulation under circuit-level noise.",
                      "platform_or_code": None, "headline_numbers": []},
        "keywords": ["decoder", "threshold", "circuit-level noise"], "builds_on": None,
    }


def _record(model_out, refs):
    return build_record(_paper(), model_out, refs, "m", "low", "2026-12-11T03:30:00+00:00")


GOOD = [{"name": "A. Author", "affiliations": ["Example University"]}]


@pytest.mark.parametrize("value", [GOOD, [], None])
def test_record_places_affiliations_after_authors_and_validates(model_out, value):
    record = _record(model_out, {"source": "fulltext", "references": [], "affiliations": value})
    keys = list(record)
    assert keys[keys.index("authors") + 1] == "affiliations"
    assert record["affiliations"] == value
    assert list(Draft202012Validator(record_schema(TAXONOMY)).iter_errors(record)) == []


def test_old_refs_file_gives_null_and_record_without_key_validates(model_out):
    record = _record(model_out, {"source": "abstract", "references": []})
    assert record["affiliations"] is None
    del record["affiliations"]  # a record written before the field existed
    assert list(Draft202012Validator(record_schema(TAXONOMY)).iter_errors(record)) == []


@pytest.mark.parametrize("bad", [
    [{"name": "A. Author", "affiliations": []}],
    [{"name": "A. Author", "affiliations": ["X"], "email": "a@x.org"}],
    [{"name": "", "affiliations": ["X"]}],
    [{"name": "A. Author", "affiliations": [""]}],
    [{"name": "A. Author"}],
])
def test_bad_affiliation_entries_fail_validation(model_out, bad):
    record = _record(model_out, {"source": "fulltext", "references": [], "affiliations": bad})
    assert list(Draft202012Validator(record_schema(TAXONOMY)).iter_errors(record))


def test_every_stored_record_validates():
    validator = Draft202012Validator(record_schema(TAXONOMY))
    files = sorted((ROOT / "data" / "papers").rglob("*.json"))
    assert files
    for path in files:
        errors = list(validator.iter_errors(json.loads(path.read_text())))
        assert errors == [], f"{path.name}: {errors[:1]}"
