# quant-ph Navigator

**Site: https://jafanello.github.io/quantph-navigator/**

A static website that shows each working day's new arXiv quant-ph papers already read, summarised and tagged, so that a quantum computing scientist can decide in about five minutes what is worth opening.

Every paper gets tags from a fixed taxonomy (regime, layer, nature, research area, application area, impact field), a summary of two or three sentences, key facts with the section each number came from, keywords, and a note on what it builds on. The site offers filters on every tag and on institution, search over the archive, and several views: the day's summaries, a key-facts table, a shortlist ranked by a profile that stays in the reader's browser, and trends over time. Two pages go further. Select dates shows several announcement days or a date range together. Affiliations finds papers by institution, place or author, with author groups built from shared papers.

**The summaries and tags are written by an AI model and can be wrong.** Each paper links to its arXiv page, and each page has a link for reporting an error.

## How it works

Everything deterministic is a tested Python script. A language model does only the reading.

1. `pipeline/list_day.py` reads the day's new submissions and cross-lists from arXiv's listing page and completes the metadata from the arXiv API.
2. `pipeline/fulltext.py` downloads each paper's HTML version, strips it to text and keeps the arXiv identifiers and DOIs found in its reference list (not the citation text), and the affiliations that its author block marks explicitly. A paper without an HTML version is read from its abstract.
3. `pipeline/batch.py` groups papers into batches of at most three. One Claude Code subagent per batch (`.claude/agents/paper-classifier.md`, following `pipeline/prompts/classify.md`) writes one JSON file per paper.
4. `pipeline/validate.py` checks every file against a JSON Schema generated from `taxonomy.yaml`. A tag outside the closed lists is rejected.
5. `pipeline/assemble.py` merges valid output with the metadata into one record per paper under `data/papers/YYYY/MM/`, with the optional `affiliations` field, and writes the day's coverage to `data/coverage/`. A paper without a valid output gets no record; it is listed as failed and retried on the next run (`pipeline/pending.py`).
6. `pipeline/build_site.py` turns the records into the site's data files: per-day pages, citation and author links, a search index and trend counts.

The records under `data/papers/` are the canonical data. Everything the site loads is derived from them and can be rebuilt at any time.

## Repository layout

| Path | Content |
|---|---|
| `taxonomy.yaml` | The facets, their closed value lists, definitions and tie-break rules, with a version number. `docs/taxonomy.md` is the readable copy. |
| `data/papers/`, `data/coverage/` | One record per paper, and one coverage file per announcement day. `docs/record.md` describes a record. |
| `pipeline/` | The scripts, the classifier prompt and `DAILY_RUN.md`, the instructions the scheduled agent follows. |
| `site/` | The site: one HTML file, one stylesheet and one JavaScript module, with no framework and no build step. |
| `gold/`, `score.py` | A hand-corrected reference set of 100 papers and the script that scores the pipeline against it. |
| `schema/` | JSON Schemas generated from the taxonomy (`python -m pipeline.schema --write`). |
| `tests/` | Tests for the scripts. |

## Run your own copy

You need Python 3.11 or later, [uv](https://docs.astral.sh/uv/), and Claude Code signed in to a Claude subscription. No API key is involved.

```bash
uv sync
uv run pytest -q
```

To produce one day by hand, open Claude Code in the repository and ask it to follow `pipeline/DAILY_RUN.md`. That file is the complete procedure: list, download, classify, validate, assemble, commit. Downloading a day takes about half an hour, because arXiv asks for 15 seconds between page requests.

To look at the site locally:

```bash
uv run python -m pipeline.build_site --out _site
python3 -m http.server 8000 --bind 127.0.0.1 --directory _site
```

Then open `http://127.0.0.1:8000/`.

For your own deployment:

- Set `repo` under `[tool.quantph-navigator]` in `pyproject.toml` to your repository. The "report an error" links open an issue there.
- To publish on GitHub Pages, set the Pages source to "GitHub Actions" in the repository settings and create a repository variable `PUBLISH_SITE` with the value `true`. `.github/workflows/site.yml` then rebuilds and deploys the site on every push to `main`.
- To run it every day, schedule a Claude Code agent whose whole prompt is "follow `pipeline/DAILY_RUN.md`": a cloud scheduled task, a GitHub Actions cron job that runs Claude Code with a subscription token, or a scheduled task in the desktop app. arXiv's listing page for the day is ready at about 02:00 Central European time, Monday to Friday.
- If the repository sits in a cloud-synced folder, set `QPN_WORK` to a folder outside it. The pipeline writes many small temporary files there.

## Accuracy

`gold/gold.csv` holds 100 papers whose tags were drafted by a stronger model and then corrected by people. `uv run python score.py` compares the published records with it, and fails when a facet falls below the bar: 85% agreement for a facet with one value, F1 of 0.80 for a facet with several.

Scores on 11 December 2026, taxonomy 1.0.1, Claude Haiku 5.5 at low effort:

| Facet | Score | Measure |
|---|---|---|
| Regime | 0.89 | agreement |
| Layer | 0.89 | agreement |
| Nature | 0.99 | agreement |
| Research area | 0.86 | F1 |
| Application area | 0.87 | F1 |
| Impact field | 1.00 | F1 |

Read the impact-field figure with care. It rests on eight reference tags, and the rules for that facet were written after reading the same papers, so it overstates the accuracy on unseen papers. Re-score after every change to the prompt, the taxonomy or the model.

## Cost

Measured in December 2026 with Claude Haiku 5.5 at low effort: a little under one US cent per paper at list prices, so about one dollar for a day of 120 papers. Batches are kept under 100,000 tokens per request, where the model's lower price applies.

## Data and arXiv

- The site stores and shows arXiv metadata, which arXiv publishes under CC0, together with summaries and tags written for this project, the affiliations marked in the arXiv HTML author block, and links back to arxiv.org. It never stores or republishes a paper's text. Affiliations are copied as written, and e-mail addresses are never stored. Downloaded text is a temporary working file and is git-ignored.
- The scripts are a polite arXiv client: one connection, at most one request every 3 seconds to the API, at most one every 15 seconds to arxiv.org pages as its robots.txt asks, a descriptive user agent, and no retry after a 403.
- Replacements and later versions of a paper are not processed.

Thank you to arXiv for use of its open access interoperability. This project was not reviewed or approved by, nor does it necessarily express or reflect the policies or opinions of, arXiv.

## Licence

- **Code** is under the MIT licence, see [LICENSE](LICENSE). This covers the scripts, the classifier prompt, the tests and the site's HTML, CSS and JavaScript.
- **Data** is dedicated to the public domain under CC0 1.0, see [LICENSE-DATA](LICENSE-DATA). This covers `data/`, `gold/`, `taxonomy.yaml`, `docs/taxonomy.md` and the summaries, tags, key facts and keywords shown on the site.

Titles, author lists and abstracts in the records are arXiv metadata, which arXiv itself publishes under CC0. The papers they describe keep their own licences and are not part of this repository.
