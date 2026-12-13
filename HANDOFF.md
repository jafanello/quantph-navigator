# quant-ph Navigator: handoff for a new session

Read this file first, then `PROJECT_BRIEF.md`. The brief is the contract for the project; this file is the short version plus the state of things on 12 December 2026 and the practical details a new session needs. Where the two disagree, the brief wins and this file should be corrected.

## What the project is

A public static website that shows each working day's new arXiv quant-ph papers already read, summarised and tagged from a fixed taxonomy, so that a scientist can decide in about five minutes what to open.

- Site: https://jafanello.github.io/quantph-navigator/
- Repository: `jafanello/quantph-navigator` on GitHub, public, branch `main`
- Data so far: 581 papers over 5 announcement days (7 to 11 December 2026), coverage 100% on each day
- Taxonomy version 1.0.1; papers are read by Claude Haiku 5.5 at effort `low`

## State on 12 December 2026

All six checkpoints of the brief are reached: the repository is public, the site is live, and the weekday schedule is on.

- Added on 2026-12-12 at the maintainer's request: the select-dates and affiliations pages (see the brief). The change to `pipeline/fulltext.py` and `pipeline/assemble.py` takes effect in the next scheduled run once pushed.

Not yet shown, in order of importance:

1. **A real scheduled run.** The first is due Monday 14 December 2026 at about 03:30 Europe/Rome. Nothing proves yet that the cloud run can push to `main`, that its push triggers a site deployment, or that it finishes by 07:00.
2. Five consecutive scheduled runs finished by 07:00 without help (acceptance box).
3. Coverage of at least 98% on scheduled runs (acceptance box).
4. One daily run's cost measured and reported (acceptance box). The estimate is about one dollar for 120 papers.
5. A three-facet filter link opened in a second browser (acceptance box). In a fresh page it showed the same 13 papers as a direct count.

Known gaps and open questions:

- The brief asks for a backfill of 10 working days; 5 are done.
- The copied-text check (no 15 consecutive words from the paper in a summary) ran against the full text for 14 papers and against the abstract only for the other 567. Re-downloading those takes about 2.4 hours.
- Four reviewer suggestions on the gold set are held, not applied: 2612.14214, 2612.16971 and 2612.17014 (layer `both` to `software`), and 2612.12347 (drop `quantum-algorithms`). There is also an unresolved pattern of `software` against `neither` on the layer facet.
- Replacements and later versions of a paper are not processed (out of scope for version 1).
- Four spreadsheet files in `gold/` are the maintainer's working copies and are deliberately not committed: `gold.xlsx`, `gold1.xlsx`, `gold2.xlsx`, `gold2.csv`. Leave them alone.

## How it works

Everything deterministic is a tested Python script. A language model only reads papers.

| Step | Script | What it does |
|---|---|---|
| List | `pipeline/list_day.py` | Reads the day's new submissions and cross-lists from arXiv's listing page, completes metadata from the arXiv API |
| Download | `pipeline/fulltext.py` | Fetches each paper's HTML version, strips it to text, keeps arXiv IDs and DOIs from the reference list. Falls back to the abstract. Resumable, in slices of 25 |
| Affiliations | `pipeline/affiliations.py` | Takes affiliations from the author block of each paper's HTML version, only where it marks them. Backfill: `python -m pipeline.affiliations fetch` (one HTML request every 15 seconds, resumable), then `python -m pipeline.affiliations apply`. Groups papers by institution and ties authors to affiliations by name, only when unambiguous |
| Batch | `pipeline/batch.py` | Groups papers into batches of at most 3 papers and 130,000 characters |
| Classify | `.claude/agents/paper-classifier.md` with `pipeline/prompts/classify.md` | One subagent per batch writes one JSON file per paper |
| Validate | `pipeline/validate.py` | Checks each file against the schema generated from `taxonomy.yaml`; rejects tags outside the closed lists and summaries that copy 15 or more consecutive words |
| Assemble | `pipeline/assemble.py` | Writes one record per valid paper to `data/papers/YYYY/MM/` and the day's coverage to `data/coverage/` |
| Retry | `pipeline/pending.py` | Rebuilds the listing of earlier days that still have failed papers |
| Build | `pipeline/build_site.py` | Turns the records into the site's data files under `_site/` |

Other pieces:

- `pipeline/arxiv.py`: the only code that talks to arXiv; it enforces the rate limits.
- `pipeline/schema.py`: generates `schema/` and `docs/taxonomy.md` from `taxonomy.yaml`.
- `pipeline/gold.py`, `gold/gold.csv`, `score.py`: the hand-corrected set of 100 papers and the script that scores the published records against it.
- `pipeline/clean.py` empties the working folder; `pipeline/usage.py` sums token usage from subagent transcripts; `pipeline/check_examples.py` checks the example papers named in the taxonomy.
- `pipeline/DAILY_RUN.md`: the complete procedure the scheduled agent follows.
- `site/`: `index.html`, `style.css` and one module `app.js`. No framework and no build step. Filter state (the institution filter is `org`: grouping keys separated by "|") and the selected dates (`days`) live in the URL; the affiliations page is `?page=people`. The shortlist profile lives in the reader's browser under the key `qpn.profile.v1`.
- Record field `affiliations` (optional, added on 2026-12-12): a list of {name, affiliations}; `[]` when the HTML marks none, `null` when there is no HTML version. The schema version stays 1.
- `docs/record.md` describes a record; `docs/example_record.json` is one.

The records under `data/papers/` are the canonical data. Everything the site loads is derived and can be rebuilt.

## Automation

**Daily run.** A cloud scheduled task on the maintainer's Claude account, named "quant-ph Navigator: daily run", runs Monday to Friday at 03:30 Europe/Rome. Its whole prompt is "follow `pipeline/DAILY_RUN.md`". The orchestrating session uses Sonnet 5.5, papers are read by Haiku 5.5 at low effort, and no connectors are attached. Its cloud environment can reach the package managers plus `arxiv.org` and `*.arxiv.org`. It commits under `data/` only and pushes to `main`. The task is managed at https://claude.ai/code/routines; a session can list it and read its run logs with the cloud scheduled-task tool.

**Publishing.** `.github/workflows/site.yml` runs on every push to `main`: the tests and `score.py`, then the site build, then the deployment to GitHub Pages. The deployment happens only when the repository variable `PUBLISH_SITE` is `true` (it is). So any push to `main`, the scheduled run's included, updates the live site within a few minutes.

Because of this, **a change to `pipeline/DAILY_RUN.md`, the classifier agent, the prompt or any script takes effect in the next scheduled run as soon as it is pushed**. Test before pushing.

## Rules that must hold

From the brief's constraints:

- No secrets in the repository, and no API key in the design.
- Never store or republish a paper's text. Only arXiv metadata, the project's own summaries and tags, and links to arxiv.org. Downloaded text is a temporary file under the working folder and is never committed.
- Polite arXiv client: at most one request every 3 seconds to the API, at most one every 15 seconds to pages on arxiv.org, one connection, a descriptive user agent without personal details, and a 403 is never retried. Only `pipeline/arxiv.py` fetches from arXiv.
- Nothing internal in the repository: no employer name, no names of people beyond commit authorship, no description of internal projects or priorities. This includes this file, commit messages and issue text.
- Summaries are in the model's own words and never copy sentences from the paper.
- A record that fails validation is retried once, then listed as failed. It is never published half-valid.

Ask the maintainer before doing any of these:

- changing the taxonomy (`taxonomy.yaml` is approved; a change needs agreement and a new version number);
- creating or changing the scheduled task;
- moving the classifier to a more expensive model or a higher effort;
- any run expected to cost more than a normal day (a backfill, re-reading the archive);
- committing or pushing. Commit and push only when asked, also for an obvious fix;
- anything on GitHub settings (Pages, variables, the GitHub App, branch rules).

The session decides alone: code structure, libraries, prompts, tests, site design details.

## Working locally

The repository sits in a cloud-synced folder, which is slow for many small files. Keep the virtual environment and the working folder outside it:

```bash
export UV_PROJECT_ENVIRONMENT="$HOME/.venvs/quantph-navigator"
export QPN_WORK="$HOME/.cache/quantph-navigator/work"
```

Tests (61 at the time of writing):

```bash
uv run -q pytest -q -p no:cacheprovider
```

Gold-set score, which fails when a facet is below the bar (85% agreement for single-value facets, F1 of 0.80 for multi-value facets):

```bash
uv run -q python score.py
```

Build the site and look at it:

```bash
uv run -q python -m pipeline.build_site --out _site
```

```bash
python3 -m http.server 8766 --bind 127.0.0.1 --directory _site
```

Port 8766 may clash with another server on the machine. Any free port works: change the number in the command and in the address opened.

Regenerate the schemas and the readable taxonomy after a taxonomy change:

```bash
uv run -q python -m pipeline.schema --write
```

Notes:

- Python 3.11 or later and `uv`. There is no Node on the maintainer's machine, so nothing in the site may need a build step.
- The shell is zsh, which does not split unquoted variables into words.
- `_site/` and `work/` are git-ignored.

## Git and GitHub

- Remote: `git@github.com:jafanello/quantph-navigator.git`. Pushing uses a deploy key configured in the repository's local git settings (`core.sshCommand`); nothing needs to be set up again. Push with `git push origin HEAD:main`.
- Commit identity is the GitHub account's no-reply address, already set in the local git settings. Do not put any other name or email into a commit.
- The `gh` command is installed but not signed in. Leave it that way unless the maintainer decides otherwise: its sign-in would grant access to all of the account's repositories.
- The public GitHub API works without sign-in (60 requests an hour) and is enough to read workflow runs: `https://api.github.com/repos/jafanello/quantph-navigator/actions/runs`.
- After a push, check that the "Site" workflow run for that commit succeeded and that the site still answers.
- In the workflow file, actions are pinned to tags that exist. `astral-sh/setup-uv` has no moving `v10` tag, so it is pinned to `v10.4.2`; check that a tag exists before changing a pin.

## How to make common changes

**A bug or feature in the site.** Edit `site/`. Add or adjust a test in `tests/test_site.py` if the data files change. Build, open the local preview, and check the page in a browser, including a filtered URL and a reload. Keep it fast for a year of data (about 30,000 papers): per-day and per-month data files, nothing that loads the whole archive at once.

**A bug or feature in a script.** Write the failing test first in `tests/`, fix, run all tests. If the change affects what a record contains, update `pipeline/schema.py`, regenerate `schema/`, update `docs/record.md`, and check that all existing records still validate.

**The classifier prompt.** Edit `pipeline/prompts/classify.md`. Then re-classify the 100 gold papers and run `score.py`; a prompt change without a new score is not finished. Re-classifying costs money (roughly one cent per paper), so say what it will cost before starting. Update the scores in `README.md` and the brief.

**The taxonomy.** Needs the maintainer's agreement first. Then bump the version in `taxonomy.yaml`, regenerate the schemas, decide with the maintainer whether existing records are re-read or migrated, and re-score.

**The daily procedure.** Edit `pipeline/DAILY_RUN.md`. The scheduled agent starts with no other context, so the file must stay complete on its own. Dry-run the changed steps locally before pushing.

**After Monday's first scheduled run.** Read the run's log, then check: the commit on `main` touches `data/` only; coverage and the failure list in `data/coverage/`; the push time against 07:00; a successful "Site" workflow run for that commit; the new day on the live site; and that the task is still enabled. Record the result in the brief's acceptance boxes.

## When something in the brief no longer matches reality

Stop, tell the maintainer, and update `PROJECT_BRIEF.md` once it is decided. Decisions in the brief carry their date; add the date to new ones in the same way. Keep `README.md` and this file in step with the brief.
