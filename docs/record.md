# Paper record

One JSON file per paper, at `data/papers/YYYY/MM/<arxiv id>.json`. These files are the canonical data; the site and every index are built from them. The exact rules are in `schema/record.schema.json`, which is generated from `taxonomy.yaml`. A full example is in [`example_record.json`](example_record.json).

A record holds arXiv metadata, our own tags and summary, and the identifiers of the works the paper cites. It never holds the paper's text, and that includes the wording of its reference list.

## Fields

| Field | Content | Origin |
|---|---|---|
| `schema_version` | Version of this record layout (now `1`). | pipeline |
| `id`, `version` | arXiv identifier and the version that was read. | arXiv |
| `title`, `authors`, `abstract` | As listed on arXiv. | arXiv metadata (CC0) |
| `affiliations` | Optional. A list of `{"name", "affiliations"}`, one entry per author of the HTML author block that has at least one affiliation. `[]` when the HTML marks none; `null` when there is no HTML version. Absent in records written before it was added. | arXiv HTML author block, explicit affiliation markup only |
| `categories`, `primary_category`, `is_cross_list` | arXiv categories; whether quant-ph is a cross-list. | arXiv metadata |
| `announced` | Day the paper appeared in the quant-ph listing. | arXiv listing |
| `submitted`, `license`, `comment`, `journal_ref`, `doi` | Optional arXiv metadata; `null` when absent. | arXiv metadata |
| `source` | `fulltext` if the classifier read the HTML full text, `abstract` if only the abstract was available. | pipeline |
| `fulltext_chars`, `truncated` | Length of the stripped text, and whether it was cut to fit the reading limit. | pipeline |
| `classification` | Everything the model wrote; see below. | model |
| `references` | One entry per cited work, holding the arXiv identifiers and DOIs found in the citation. Both lists are empty when the citation names neither. The citation text is not stored. | extracted by script |

Affiliations are copied as written, with white space tidied, and only where the HTML marks them explicitly as an affiliation or address. E-mail addresses and any other text of the author block are never stored. Notes that some sources put under the affiliation command although they are not one ("Equal contributions.", "Corresponding author", "contributed equally", a correspondence note, a bare "E-mail:" label) are dropped, and so are ORCID iDs written into one. arXiv's own metadata (listing page and API) carries no affiliations. To fill in records that were written earlier, run `python -m pipeline.affiliations fetch` and then `python -m pipeline.affiliations apply`.

## Inside `classification`

| Field | Content |
|---|---|
| `taxonomy_version` | Taxonomy version the tags were given under. New classifier output must carry the current version; a record already in the archive keeps the version it was tagged with. |
| `model`, `effort`, `classified_at` | Which model wrote it, at what reasoning effort, and when. |
| `tags` | One value for `regime`, `layer`, `nature`; lists for `research_area` (1 to 3), `application_area`, `impact_field`. Only values from `taxonomy.yaml` pass. |
| `confidence` | `high`, `medium` or `low` for each single-value facet. |
| `summary` | Two or three sentences in the model's own words (120 to 900 characters). |
| `key_facts` | `main_claim`, `method`, `platform_or_code`, and up to six `headline_numbers`, each with the quantity, the value as stated in the paper, and the section it comes from. |
| `keywords` | Three to eight free keywords, used for search only. |
| `builds_on` | One sentence on the prior work the paper extends, or `null`. |

## What is checked

- Every tag must be in the closed lists; an unknown tag, a missing facet or an extra field rejects the whole record.
- The classifier's answer is checked first (`schema/classifier_output.schema.json`), then the assembled record. A paper that fails after one retry goes on the failure list for the day and is not published.
- `tests/test_pipeline.py` covers these cases and checks that the example record and the generated schema files match the current taxonomy.

The example record was produced during the feasibility test, before the taxonomy was approved. It illustrates the layout and is not published data.
