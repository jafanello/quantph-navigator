"""Score the pipeline's tags against the gold set.

Usage:  python score.py [--records data/papers] [--gold gold/gold.csv]
                        [--include-unreviewed] [--show-disagreements]

Single-value facets (regime, layer, nature): share of papers where the
pipeline's value equals the gold value. Bar: 0.85.
Multi-value facets (research area, application area, impact field): F1 over
all (paper, value) pairs. Bar: 0.80.
Exit code 1 if any facet is below its bar.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pipeline.gold import facets, read_gold
from pipeline.schema import ROOT, load_taxonomy

SINGLE_BAR = 0.85
MULTI_BAR = 0.80


def load_records(folder: Path) -> dict[str, dict]:
    return {p.stem: json.loads(p.read_text())["classification"]["tags"] for p in folder.rglob("*.json")}


def score(predicted: dict[str, dict], gold: dict[str, dict], taxonomy: dict) -> dict:
    """Compare tags for the papers present in both. Returns per-facet numbers and disagreements."""
    single, multi = facets(taxonomy)
    ids = sorted(set(predicted) & set(gold))
    result = {"papers": len(ids), "missing_records": sorted(set(gold) - set(predicted)), "facets": {}, "disagreements": []}
    for name in single:
        hits = sum(predicted[i][name] == gold[i][name] for i in ids)
        value = hits / len(ids) if ids else None
        result["facets"][name] = {"kind": "single", "agreement": value, "bar": SINGLE_BAR,
                                  "passes": value is not None and value >= SINGLE_BAR}
        result["disagreements"] += [
            {"id": i, "facet": name, "pipeline": predicted[i][name], "gold": gold[i][name]}
            for i in ids if predicted[i][name] != gold[i][name]
        ]
    for name in multi:
        tp = fp = fn = exact = 0
        for i in ids:
            p, g = set(predicted[i][name]), set(gold[i][name])
            tp, fp, fn = tp + len(p & g), fp + len(p - g), fn + len(g - p)
            exact += p == g
            if p != g:
                result["disagreements"].append({"id": i, "facet": name, "pipeline": sorted(p), "gold": sorted(g)})
        precision = tp / (tp + fp) if tp + fp else None
        recall = tp / (tp + fn) if tp + fn else None
        f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None
        result["facets"][name] = {"kind": "multi", "precision": precision, "recall": recall, "f1": f1,
                                  "exact_match": exact / len(ids) if ids else None, "bar": MULTI_BAR,
                                  "passes": f1 is not None and f1 >= MULTI_BAR}
    return result


def _fmt(x: float | None) -> str:
    return "  n/a" if x is None else f"{x:5.3f}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--records", type=Path, default=ROOT / "data" / "papers")
    ap.add_argument("--gold", type=Path, default=ROOT / "gold" / "gold.csv")
    ap.add_argument("--include-unreviewed", action="store_true", help="also score rows nobody has reviewed yet")
    ap.add_argument("--show-disagreements", action="store_true")
    args = ap.parse_args()

    taxonomy = load_taxonomy()
    sheet = read_gold(args.gold, taxonomy)
    reviewed = {i: r["tags"] for i, r in sheet.items() if r["reviewed"] or args.include_unreviewed}
    print(f"gold sheet: {len(sheet)} papers, {sum(r['reviewed'] for r in sheet.values())} reviewed, {len(reviewed)} scored")
    if not reviewed:
        raise SystemExit("nothing to score: no reviewed rows (use --include-unreviewed to score the drafts)")
    result = score(load_records(args.records), reviewed, taxonomy)
    if result["missing_records"]:
        print(f"no pipeline record for {len(result['missing_records'])} gold papers: {' '.join(result['missing_records'][:10])}")
    print(f"papers compared: {result['papers']}\n")
    print(f"{'facet':<18}{'score':>7}{'bar':>6}  result   detail")
    ok = True
    for name, f in result["facets"].items():
        if f["kind"] == "single":
            value, detail = f["agreement"], "agreement"
        else:
            value = f["f1"]
            detail = f"F1 (precision {_fmt(f['precision']).strip()}, recall {_fmt(f['recall']).strip()}, exact match {_fmt(f['exact_match']).strip()})"
        ok &= f["passes"]
        print(f"{name:<18}{_fmt(value):>7}{f['bar']:>6.2f}  {'pass' if f['passes'] else 'BELOW'}    {detail}")
    if args.show_disagreements:
        print()
        for d in result["disagreements"]:
            print(f"{d['id']}  {d['facet']}: pipeline {d['pipeline']}  gold {d['gold']}")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
