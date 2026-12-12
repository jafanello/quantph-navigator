"""A failed paper is retried on a later run without touching the records already published."""
import copy
import json
import sys

import pytest

from pipeline import assemble
from pipeline.build_site import status
from pipeline.pending import pending
from pipeline.schema import load_taxonomy
from tests.test_pipeline import good_record  # noqa: F401  (fixture)

TAXONOMY = load_taxonomy()
DAY = "2026-12-10"


def paper(pid):
    return {
        "id": pid, "version": 1, "title": f"Title of {pid}", "authors": ["A. One"], "abstract": "An abstract.",
        "categories": ["quant-ph"], "primary_category": "quant-ph", "is_cross_list": False, "announced": DAY,
        "submitted": None, "license": None, "comment": None, "journal_ref": None, "doi": None,
    }


@pytest.fixture
def run(tmp_path, monkeypatch):
    work, records, coverage = tmp_path / "work", tmp_path / "papers", tmp_path / "coverage"
    monkeypatch.setattr(assemble, "WORK", work)
    monkeypatch.setattr(assemble, "MODEL_OUT", work / "model_out")

    def go(listing):
        path = work / "listing.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(listing))
        monkeypatch.setattr(sys, "argv", ["assemble", str(path), "--model", "claude-haiku-5-5", "--effort", "low",
                                          "--out", str(records), "--coverage", str(coverage)])
        assemble.main()
        return json.loads((coverage / f"{DAY}.json").read_text())

    return work, records, coverage, go


def write_output(work, good, pid):
    out = copy.deepcopy(good)
    out["id"] = pid
    (work / "model_out").mkdir(parents=True, exist_ok=True)
    (work / "model_out" / f"{pid}.json").write_text(json.dumps(out))


def test_failed_paper_is_retried_and_published_records_are_kept(run, good_record):  # noqa: F811
    work, records, coverage, go = run
    first, second = "2612.00001", "2612.00002"
    write_output(work, good_record, first)
    bad = copy.deepcopy(good_record)
    bad["id"] = second
    bad["tags"]["nature"] = "breakthrough"  # not in the closed list
    (work / "model_out" / f"{second}.json").write_text(json.dumps(bad))

    cov = go({"date": DAY, "papers": [paper(first), paper(second)]})
    assert (cov["listed"], cov["valid"], cov["coverage"]) == (2, 1, 0.5)
    assert [f["id"] for f in cov["failures"]] == [second] and cov["failures"][0]["paper"]["title"] == f"Title of {second}"
    assert not (records / "2026" / "12" / f"{second}.json").exists()  # never published half-valid
    published = (records / "2026" / "12" / f"{first}.json").read_text()

    # The site's status data names the failed paper but does not carry its metadata.
    runs = status([], coverage, TAXONOMY, "2026-12-11T03:30:00+00:00")["runs"]
    assert runs[0]["failures"] == [{"id": second, "errors": cov["failures"][0]["errors"][:3]}]

    # Next run: working files are gone, the listing is rebuilt from the repository.
    days = pending(coverage, records, since="2026-12-01")
    listing, retry = days[DAY]
    assert retry == [second] and [p["id"] for p in listing["papers"]] == [first, second]
    assert pending(coverage, records, since="2026-12-11") == {}  # too old to retry
    for stale in (work / "model_out").glob("*.json"):
        stale.unlink()
    write_output(work, good_record, second)

    cov = go(listing)
    assert (cov["listed"], cov["valid"], cov["coverage"], cov["failures"]) == (2, 2, 1.0, [])
    assert (records / "2026" / "12" / f"{first}.json").read_text() == published  # kept as it was
    assert (records / "2026" / "12" / f"{second}.json").exists()
    assert pending(coverage, records, since="2026-12-01") == {}


def test_clean_empties_only_the_pipeline_folders(tmp_path):
    from pipeline.clean import clean

    for name in ("input", "model_out"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "2612.00001.md").write_text("x")
    (tmp_path / "fetch_2026-12-10.log").write_text("x")
    (tmp_path / "notes").mkdir()
    (tmp_path / ".last_request").write_text("0")
    assert sorted(clean(tmp_path)) == ["fetch_2026-12-10.log", "input", "model_out"]
    assert sorted(p.name for p in tmp_path.iterdir()) == [".last_request", "notes"]


def test_fulltext_downloads_in_slices(tmp_path, monkeypatch, capsys):
    """--max-new stops after N downloads; the same command again continues, then reports nothing left."""
    import sys
    from pipeline import fulltext

    listing = tmp_path / "listing.json"
    listing.write_text(json.dumps({"papers": [{"id": f"2612.0000{i}"} for i in range(5)]}))
    done: set[str] = set()

    def fake_process(paper, *, force=False):
        if paper["id"] in done:
            return {"id": paper["id"], "skipped": True}
        done.add(paper["id"])
        return {"id": paper["id"], "http": 200}

    monkeypatch.setattr(fulltext, "process", fake_process)
    monkeypatch.setattr(fulltext, "WORK", tmp_path)
    last_lines = []
    for _ in range(3):
        monkeypatch.setattr(sys, "argv", ["fulltext", str(listing), "--max-new", "2"])
        fulltext.main()
        last_lines.append(capsys.readouterr().out.strip().splitlines()[-1])
    assert last_lines == [
        "slice done: 2 downloaded, 3 left to check",
        "slice done: 2 downloaded, 1 left to check",
        "slice done: 1 downloaded, 0 left to check",
    ]
    assert len(done) == 5
