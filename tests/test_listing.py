"""The listing-page parser, tested on a synthetic page in arXiv's layout."""

import pytest

from pipeline.list_day import parse_listing_page

LISTING_PAGE = """<html><body><div id='dlpage'>
<h3>Showing new listings for Friday, 11 December 2026</h3>
<dl id='articles'><h3>New submissions (showing 1 of 1 entries)</h3>
<dt><a name='item1'>[1]</a> <a href ="/abs/2612.00001" title="Abstract" id="2612.00001"> arXiv:2612.00001 </a>
 [<a href="/pdf/2612.00001" title="Download PDF">pdf</a>, <a href="https://arxiv.org/html/2612.00001v2" title="View HTML">html</a>]</dt>
<dd><div class='meta'>
<div class='list-title mathjax'><span class='descriptor'>Title:</span> A first   paper</div>
<div class='list-authors'><a href="#">A. One</a>, <a href="#">B. Two</a></div>
<div class='list-subjects'><span class='descriptor'>Subjects:</span>
 <span class="primary-subject">Quantum Physics (quant-ph)</span>; Statistical Mechanics (cond-mat.stat-mech)</div>
<p class='mathjax'> An abstract with $x^2$. </p></div></dd></dl>
<dl id='articles'><h3>Cross submissions (showing 1 of 1 entries)</h3>
<dt><a name='item2'>[2]</a> <a href ="/abs/2612.00002" title="Abstract" id="2612.00002"> arXiv:2612.00002 </a> (cross-list from hep-th)
 [<a href="/pdf/2612.00002" title="Download PDF">pdf</a>]</dt>
<dd><div class='meta'>
<div class='list-title mathjax'><span class='descriptor'>Title:</span> A cross-list</div>
<div class='list-authors'><a href="#">C. Three</a></div>
<div class='list-subjects'><span class='descriptor'>Subjects:</span>
 <span class="primary-subject">High Energy Physics - Theory (hep-th)</span>; Quantum Physics (quant-ph)</div>
<p class='mathjax'>Second abstract.</p></div></dd></dl>
<dl id='articles'><h3>Replacement submissions (showing 1 of 1 entries)</h3>
<dt><a name='item3'>[3]</a> <a href ="/abs/2501.00003" title="Abstract" id="2501.00003"> arXiv:2501.00003 </a> (replaced)</dt>
<dd><div class='meta'><div class='list-title mathjax'><span class='descriptor'>Title:</span> Old</div>
<div class='list-authors'><a href="#">D. Four</a></div></div></dd></dl>
</div></body></html>"""


def test_keeps_new_and_cross_only():
    listing = parse_listing_page(LISTING_PAGE)
    assert listing["date"] == "2026-12-11"
    assert listing["counts"] == {"new": 1, "cross": 1, "replace": 1}
    first, second = listing["papers"]
    assert first == {
        "id": "2612.00001", "version": 2, "title": "A first paper", "authors": ["A. One", "B. Two"],
        "abstract": "An abstract with $x^2$.", "categories": ["quant-ph", "cond-mat.stat-mech"],
        "primary_category": "quant-ph", "announce_type": "new", "is_cross_list": False,
        "license": None, "announced": "2026-12-11",
    }
    assert (second["id"], second["version"], second["primary_category"], second["is_cross_list"]) == (
        "2612.00002", None, "hep-th", True)


def test_refuses_a_partial_day():
    with pytest.raises(ValueError):
        parse_listing_page(LISTING_PAGE.replace("New submissions (showing 1 of 1", "New submissions (showing 1 of 3"))


def test_refuses_a_page_without_a_date():
    with pytest.raises(ValueError):
        parse_listing_page(LISTING_PAGE.replace("Showing new listings for", "Listings for"))


def test_batches_respect_paper_and_size_limits():
    from pipeline.batch import make_batches

    sizes = {"a": 60_000, "b": 60_000, "c": 60_000, "d": 10_000, "e": 10_000, "f": 10_000, "g": 10_000, "h": 200_000}
    assert make_batches(sizes) == [["a", "b"], ["c", "d", "e"], ["f", "g"], ["h"]]
