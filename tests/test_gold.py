"""Gold-set sampling, the review sheet and the scoring arithmetic."""

import csv

import pytest

from pipeline.gold import COLUMNS, import_sheet, pick_sample, read_gold
from pipeline.list_day import parse_pastweek_page
from pipeline.schema import load_taxonomy
from score import score

TAXONOMY = load_taxonomy()


def tags(regime="nisq", layer="software", nature="theory", research=("quantum-algorithms",), application=(), impact=()):
    return {"regime": regime, "layer": layer, "nature": nature, "research_area": list(research),
            "application_area": list(application), "impact_field": list(impact)}


def test_sample_is_reproducible_and_spread_over_days():
    papers = [{"id": f"2612.{i:05d}", "announced": "2026-12-10" if i < 60 else "2026-12-11"} for i in range(200)]
    first = pick_sample(papers, 100, seed=1)
    assert first == pick_sample(list(reversed(papers)), 100, seed=1)
    assert len({p["id"] for p in first}) == 100
    assert sum(p["announced"] == "2026-12-10" for p in first) == 30
    assert first != pick_sample(papers, 100, seed=2)


def test_score_single_and_multi_facets():
    gold = {"a": tags(), "b": tags(regime="fault-tolerant", research=("error-correction", "quantum-algorithms")),
            "c": tags(application=("chemistry",)), "d": tags()}
    predicted = {"a": tags(), "b": tags(regime="nisq", research=("error-correction",)),
                 "c": tags(application=("chemistry", "materials")), "extra": tags()}
    result = score(predicted, gold, TAXONOMY)
    assert result["papers"] == 3 and result["missing_records"] == ["d"]
    assert result["facets"]["regime"]["agreement"] == pytest.approx(2 / 3)
    assert not result["facets"]["regime"]["passes"]
    assert result["facets"]["layer"]["agreement"] == 1.0 and result["facets"]["layer"]["passes"]
    area = result["facets"]["research_area"]  # tp 3, fp 0, fn 1
    assert (area["precision"], area["recall"]) == (1.0, pytest.approx(0.75))
    assert area["f1"] == pytest.approx(6 / 7)
    app = result["facets"]["application_area"]  # tp 1, fp 1, fn 0
    assert app["f1"] == pytest.approx(2 / 3)
    assert result["facets"]["impact_field"]["f1"] is None  # nothing tagged on either side
    assert {"id": "b", "facet": "regime", "pipeline": "nisq", "gold": "fault-tolerant"} in result["disagreements"]


def _sheet(tmp_path, **overrides):
    row = dict.fromkeys(COLUMNS, "")
    row.update(id="2612.00001", regime="nisq", layer="software", nature="theory",
               research_area="quantum-algorithms; error-mitigation", reviewed_by="AB")
    row.update(overrides)
    path = tmp_path / "gold.csv"
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerow(row)
    return path


def test_gold_sheet_is_read_and_checked_against_the_taxonomy(tmp_path):
    sheet = read_gold(_sheet(tmp_path), TAXONOMY)
    assert sheet["2612.00001"]["reviewed"]
    assert sheet["2612.00001"]["tags"]["research_area"] == ["quantum-algorithms", "error-mitigation"]
    assert sheet["2612.00001"]["tags"]["impact_field"] == []
    with pytest.raises(ValueError, match="not in the taxonomy"):
        read_gold(_sheet(tmp_path, nature="breakthrough"), TAXONOMY)
    with pytest.raises(ValueError, match="research_area"):
        read_gold(_sheet(tmp_path, research_area=""), TAXONOMY)


PASTWEEK = """<html><body>
<dl id='articles'><h3>Fri, 11 Dec 2026 (showing 2 of 2 entries )</h3>
<dt><a name='item1'>[1]</a> <a href ="/abs/2612.00001" title="Abstract"> arXiv:2612.00001 </a>
 [<a href="https://arxiv.org/html/2612.00001v1" title="View HTML">html</a>]</dt>
<dd><div class='meta'><div class='list-title mathjax'><span class='descriptor'>Title:</span> One</div>
<div class='list-authors'><a href="#">A. One</a></div>
<div class='list-subjects'><span class="primary-subject">Quantum Physics (quant-ph)</span></div></div></dd>
<dt><a name='item2'>[2]</a> <a href ="/abs/2612.00002" title="Abstract"> arXiv:2612.00002 </a> (cross-list from hep-th)</dt>
<dd><div class='meta'><div class='list-title mathjax'><span class='descriptor'>Title:</span> Two</div>
<div class='list-authors'><a href="#">B. Two</a></div>
<div class='list-subjects'><span class="primary-subject">High Energy Physics - Theory (hep-th)</span>; Quantum Physics (quant-ph)</div></div></dd></dl>
<dl id='articles'><h3>Thu, 10 Dec 2026 (showing 1 of 1 entries )</h3>
<dt><a name='item3'>[3]</a> <a href ="/abs/2612.00003" title="Abstract"> arXiv:2612.00003 </a></dt>
<dd><div class='meta'><div class='list-title mathjax'><span class='descriptor'>Title:</span> Three</div>
<div class='list-authors'><a href="#">C. Three</a></div>
<div class='list-subjects'><span class="primary-subject">Quantum Physics (quant-ph)</span></div></div></dd></dl>
</body></html>"""


def test_pastweek_page_gives_one_listing_per_day():
    days = parse_pastweek_page(PASTWEEK)
    assert [(d["date"], d["counts"]) for d in days] == [
        ("2026-12-11", {"new": 1, "cross": 1}), ("2026-12-10", {"new": 1, "cross": 0})]
    assert days[0]["papers"][1]["is_cross_list"] and days[0]["papers"][1]["primary_category"] == "hep-th"
    with pytest.raises(ValueError):
        parse_pastweek_page(PASTWEEK.replace("showing 2 of 2", "showing 2 of 9"))


def test_sheet_saved_from_a_spreadsheet_program_is_restored(tmp_path):
    drafts = tmp_path / "draft.csv"
    base = {c: "" for c in COLUMNS}
    rows = [
        base | {"id": "2612.06471", "title": "Středa relation", "url": "https://arxiv.org/abs/2612.06471",
                "announced": "2026-12-07", "regime": "nisq", "layer": "software", "nature": "theory",
                "research_area": "quantum-algorithms; error-mitigation"},
        base | {"id": "2612.10250", "title": "B", "url": "https://arxiv.org/abs/2612.10250",
                "announced": "2026-12-09", "regime": "nisq", "layer": "software", "nature": "application",
                "research_area": "quantum-machine-learning", "impact_field": "drug-design"},
    ]
    with drafts.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    sheet = tmp_path / "sheet.csv"
    sheet.write_text(
        "\ufeff" + ";".join(COLUMNS) + "\r\n"
        "261.206.471;St≈ôeda relation;https://arxiv.org/abs/2612.06471;07/12/2026;;both;software;theory;"
        "\"quantum-algorithms;error-mitigation\";;;;;\"fine; kept\"\r\n"
        "261.210.250;B;https://arxiv.org/abs/2612.10250;09/12/2026;;nisq;software;application;"
        "quantum-machine-learning;;;;AB;not drug design\r\n",
        encoding="utf-8",
    )
    merged = {r["id"]: r for r in import_sheet(sheet, drafts, reviewed_by="team")}
    first, second = merged["2612.06471"], merged["2612.10250"]
    assert first["title"] == "Středa relation" and first["announced"] == "2026-12-07"
    assert first["regime"] == "both" and first["research_area"] == "quantum-algorithms; error-mitigation"
    assert first["reviewed_by"] == "team" and first["reviewer_comment"] == "fine; kept"
    assert second["impact_field"] == "" and second["reviewed_by"] == "AB"

    sheet.write_text(sheet.read_text(encoding="utf-8").replace("2612.10250", "2612.99999"), encoding="utf-8")
    with pytest.raises(ValueError, match="does not match the sample"):
        import_sheet(sheet, drafts)
