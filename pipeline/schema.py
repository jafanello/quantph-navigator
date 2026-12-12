"""JSON Schema for classifier output, generated from taxonomy.yaml.

The taxonomy file is the only place where tag values are defined. This module
turns it into a schema so that any value outside the closed lists is rejected.

Usage:  python -m pipeline.schema              # classifier-output schema
        python -m pipeline.schema --record     # full paper-record schema
        python -m pipeline.schema --markdown   # readable taxonomy tables
        python -m pipeline.schema --write      # refresh schema/ and docs/
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
TAXONOMY_PATH = ROOT / "taxonomy.yaml"


def load_taxonomy(path: Path = TAXONOMY_PATH) -> dict:
    return yaml.safe_load(path.read_text())


def _text(min_len: int, max_len: int) -> dict:
    return {"type": "string", "minLength": min_len, "maxLength": max_len}


def model_output_schema(taxonomy: dict) -> dict:
    """Schema for the part of a record that the model writes."""
    tags, required_tags, confidence = {}, [], {}
    for name, facet in taxonomy["facets"].items():
        values = [v["id"] for v in facet["values"]]
        required_tags.append(name)
        if facet["type"] == "single":
            tags[name] = {"enum": values}
            confidence[name] = {"enum": taxonomy["confidence_levels"]}
        else:
            tags[name] = {
                "type": "array",
                "items": {"enum": values},
                "uniqueItems": True,
                "minItems": facet.get("min", 0),
                **({"maxItems": facet["max"]} if "max" in facet else {}),
            }
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "quant-ph Navigator classifier output",
        "type": "object",
        "additionalProperties": False,
        "required": ["id", "taxonomy_version", "tags", "confidence", "summary", "key_facts", "keywords", "builds_on"],
        "properties": {
            "id": {"type": "string", "pattern": r"^(\d{4}\.\d{4,5}|[a-z\-]+(\.[A-Z]{2})?/\d{7})$"},
            "taxonomy_version": {"const": taxonomy["version"]},
            "tags": {
                "type": "object",
                "additionalProperties": False,
                "required": required_tags,
                "properties": tags,
            },
            "confidence": {
                "type": "object",
                "additionalProperties": False,
                "required": list(confidence),
                "properties": confidence,
            },
            "summary": _text(120, 900),
            "key_facts": {
                "type": "object",
                "additionalProperties": False,
                "required": ["main_claim", "method", "platform_or_code", "headline_numbers"],
                "properties": {
                    "main_claim": _text(20, 400),
                    "method": _text(10, 400),
                    "platform_or_code": {"anyOf": [{"type": "null"}, _text(2, 200)]},
                    "headline_numbers": {
                        "type": "array",
                        "maxItems": 6,
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["quantity", "value", "section"],
                            "properties": {
                                "quantity": _text(2, 120),
                                "value": _text(1, 120),
                                "section": _text(1, 120),
                            },
                        },
                    },
                },
            },
            "keywords": {"type": "array", "minItems": 3, "maxItems": 8, "uniqueItems": True, "items": _text(2, 60)},
            "builds_on": {"anyOf": [{"type": "null"}, _text(10, 400)]},
        },
    }


RECORD_SCHEMA_VERSION = 1
_ARXIV_ID = r"^(\d{4}\.\d{4,5}|[a-z\-]+(\.[A-Z]{2})?/\d{7})$"


def _nullable(schema: dict) -> dict:
    return {"anyOf": [{"type": "null"}, schema]}


def record_schema(taxonomy: dict) -> dict:
    """Schema for one canonical paper file, data/papers/YYYY/MM/<id>.json.

    arXiv metadata (CC0) + how the paper was read + the classifier's output +
    the identifiers of the works it cites. No full text and no citation text.
    """
    out = model_output_schema(taxonomy)["properties"]
    string = {"type": "string"}
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "quant-ph Navigator paper record",
        "type": "object",
        "additionalProperties": False,
        "required": [
            "schema_version", "id", "version", "title", "authors", "abstract", "categories",
            "primary_category", "is_cross_list", "announced", "source", "classification", "references",
        ],
        "properties": {
            "schema_version": {"const": RECORD_SCHEMA_VERSION},
            "id": {"type": "string", "pattern": _ARXIV_ID},
            "version": {"type": "integer", "minimum": 1, "description": "arXiv version that was read"},
            "title": {"type": "string", "minLength": 1},
            "authors": {"type": "array", "items": string, "minItems": 1},
            "affiliations": {
                "type": ["array", "null"],
                "description": "author affiliations from the arXiv HTML author block; [] if none marked, null if no HTML",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["name", "affiliations"],
                    "properties": {
                        "name": {"type": "string", "minLength": 1},
                        "affiliations": {"type": "array", "items": {"type": "string", "minLength": 1}, "minItems": 1},
                    },
                },
            },
            "abstract": {"type": "string", "description": "arXiv abstract (CC0 metadata)"},
            "categories": {"type": "array", "items": string, "minItems": 1},
            "primary_category": string,
            "is_cross_list": {"type": "boolean"},
            "announced": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$", "description": "announcement day"},
            "submitted": _nullable(string),
            "license": _nullable(string),
            "comment": _nullable(string),
            "journal_ref": _nullable(string),
            "doi": _nullable(string),
            "source": {"enum": ["fulltext", "abstract"], "description": "what the classifier read"},
            "fulltext_chars": _nullable({"type": "integer", "minimum": 0}),
            "truncated": _nullable({"type": "boolean"}),
            "classification": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "taxonomy_version", "model", "effort", "classified_at",
                    "tags", "confidence", "summary", "key_facts", "keywords", "builds_on",
                ],
                "properties": {
                    # A stored record keeps the version it was tagged with, so older versions stay valid here.
                    "taxonomy_version": {"type": "string", "pattern": r"^\d+\.\d+\.\d+$"},
                    "model": string,
                    "effort": _nullable(string),
                    "classified_at": string,
                    **{k: out[k] for k in ("tags", "confidence", "summary", "key_facts", "keywords", "builds_on")},
                },
            },
            "references": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["arxiv_ids", "dois"],
                    "properties": {
                        "arxiv_ids": {"type": "array", "items": string},
                        "dois": {"type": "array", "items": string},
                    },
                },
            },
        },
    }


def taxonomy_markdown(taxonomy: dict) -> str:
    """Readable tables of the taxonomy, generated from taxonomy.yaml."""
    lines = [
        "# Taxonomy",
        "",
        f"Version `{taxonomy['version']}`. Generated from `taxonomy.yaml` by `python -m pipeline.schema --write`; edit that file, not this one.",
        "",
    ]
    for name, facet in taxonomy["facets"].items():
        kind = "one value" if facet["type"] == "single" else (
            f"{facet.get('min', 0)} to {facet['max']} values" if "max" in facet else "any number of values, often none"
        )
        lines += [f"## {facet['label']} (`{name}`, {kind})", "", facet["question"], ""]
        for rule in facet.get("rules", []):
            lines.append(f"- {rule}")
        lines += ["", "| Value | Definition | Example paper |", "|---|---|---|"]
        for v in facet["values"]:
            ex = v.get("example")
            example = f"[{ex['title']}](https://arxiv.org/abs/{ex['id']})" if ex else ""
            lines.append(f"| **{v['label']}** `{v['id']}` | {v['definition']} | {example} |")
        lines.append("")
    return "\n".join(lines)


GENERATED = {
    ROOT / "schema" / "classifier_output.schema.json": lambda t: json.dumps(model_output_schema(t), indent=2) + "\n",
    ROOT / "schema" / "record.schema.json": lambda t: json.dumps(record_schema(t), indent=2) + "\n",
    ROOT / "docs" / "taxonomy.md": taxonomy_markdown,
}


if __name__ == "__main__":
    tax = load_taxonomy()
    if "--write" in sys.argv:
        for path, render in GENERATED.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(render(tax))
            print(f"wrote {path.relative_to(ROOT)}")
    elif "--markdown" in sys.argv:
        print(taxonomy_markdown(tax))
    elif "--record" in sys.argv:
        print(json.dumps(record_schema(tax), indent=2))
    else:
        print(json.dumps(model_output_schema(tax), indent=2))
