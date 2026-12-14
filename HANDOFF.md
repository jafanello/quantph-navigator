# quant-ph Navigator: handoff for a new session

Read this file first, then `PROJECT_BRIEF.md`. The brief is the contract for the project; this file is the short version plus the state of things on 13 December 2026 and the practical details a new session needs. Where the two disagree, the brief wins and this file should be corrected.

**Here to improve the website or add a feature to it?** Read "What the project is", "Rules that must hold" and "Git and GitHub", then go straight to [Working on the website](#working-on-the-website). That section is enough to make, test and publish a site change in one session.

## What the project is

A public static website that shows each working day's new arXiv quant-ph papers already read, summarised and tagged from a fixed taxonomy, so that a scientist can decide in about five minutes what to open.

- Site: https://jafanello.github.io/quantph-navigator/
- Repository: `jafanello/quantph-navigator` on GitHub, public, branch `main`
- Data so far: 581 papers over 5 announcement days (7 to 11 December 2026), coverage 100% on each day
- Taxonomy version 1.0.1; papers are read by Claude Haiku 5.5 at effort `low`

## State on 13 December 2026

All six checkpoints of the brief are reached: the repository is public, the site is live, and the weekday schedule is on.

- Added on 2026-12-12 at the maintainer's request: the select-dates and affiliations pages (see the brief). The change to `pipeline/fulltext.py` and `pipeline/assemble.py` (affiliations in new records) is pushed and takes effect in the next scheduled run. A dry run of those two steps on real papers wrote the field correctly. All 581 records already have it: 461 show affiliations, 92 have an HTML version that marks none, 28 have no HTML version.
- Added on 2026-12-13: a Shortlist link in the top menu, and an Institution box at the bottom of the filter column (the maintainer chose the bottom).
- A one-time, read-only check is scheduled on the maintainer's computer for Monday 14 December at 08:00 (local scheduled task `quantph-check-affiliations-monday`). It confirms that the first scheduled run's new records carry `affiliations` and that the site deployed. Read its report before changing anything in the pipeline.

Not yet shown, in order of importance:

1. **A real scheduled run.** The first, on Monday 14 December 2026 at 03:31 Europe/Rome, found arXiv's listing still on Friday's day and stopped without a push; the run instructions now wait for a late listing until 05:30 (`pipeline/DAILY_RUN.md`, step 1), and the run was started again by hand that morning. Until a scheduled run pushes on its own, nothing proves that the cloud run can push to `main`, that its push triggers a site deployment, or that it finishes by 07:00.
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

**A bug or feature in the site.** See [Working on the website](#working-on-the-website).

**A bug or feature in a script.** Write the failing test first in `tests/`, fix, run all tests. If the change affects what a record contains, update `pipeline/schema.py`, regenerate `schema/`, update `docs/record.md`, and check that all existing records still validate.

**The classifier prompt.** Edit `pipeline/prompts/classify.md`. Then re-classify the 100 gold papers and run `score.py`; a prompt change without a new score is not finished. Re-classifying costs money (roughly one cent per paper), so say what it will cost before starting. Update the scores in `README.md` and the brief.

**The taxonomy.** Needs the maintainer's agreement first. Then bump the version in `taxonomy.yaml`, regenerate the schemas, decide with the maintainer whether existing records are re-read or migrated, and re-score.

**The daily procedure.** Edit `pipeline/DAILY_RUN.md`. The scheduled agent starts with no other context, so the file must stay complete on its own. Dry-run the changed steps locally before pushing.

**After Monday's first scheduled run.** Read the run's log, then check: the commit on `main` touches `data/` only; coverage and the failure list in `data/coverage/`; the push time against 07:00; a successful "Site" workflow run for that commit; the new day on the live site; and that the task is still enabled. Record the result in the brief's acceptance boxes.

## Working on the website

The site is three hand-written files in `site/` (`index.html`, `style.css`, `app.js`) plus data files that `pipeline/build_site.py` derives from the records. No framework, no build step, no Node: plain browser JavaScript in one ES module. A site-only change touches `site/` and nothing else; a change to what the site loads also touches `pipeline/build_site.py` and `tests/test_site.py`.

### Start in five minutes

```bash
export UV_PROJECT_ENVIRONMENT="$HOME/.venvs/quantph-navigator"
export QPN_WORK="$HOME/.cache/quantph-navigator/work"
uv run -q python -m pipeline.build_site --out _site
```

```bash
python3 -m http.server 8777 --bind 127.0.0.1 --directory _site
```

Open http://127.0.0.1:8777/ (any free port works; run the server in the background). The build copies `site/` into `_site/`, so after editing a `site/` file either rebuild (a few seconds) or copy the file into `_site/`. Browsers cache `app.js` and `style.css`: do a hard reload after a change before judging the result.

**Nothing tests the JavaScript automatically.** There is no Node and no JS test runner on the machine, and `tests/test_site.py` covers only the Python side (the data files the build writes). A syntax error or a broken page shows up only in a browser, so every site change is checked by hand in the local preview: drive it with the in-app browser tools if the session has them (open the page, click, read the page text and the console), or ask the maintainer to open the address. Do not write JS tests that nothing can run.

### What the site loads

| File (under `data/`) | Contents | Loaded by |
|---|---|---|
| `meta.json` | taxonomy, list of days with counts, months that have search files | every page, once |
| `day/DATE.json` | everything shown for one announcement day, including `aff` | Daily, Select dates, Shortlist, paper page |
| `day/DATE.x.json` | per-paper links: cited and citing papers, authors' other papers | paper page |
| `ids/YYMM.json` | paper id to announcement day | paper page |
| `search/YYYY-MM.json` | slim rows for keyword search | search (months loaded one after another, with progress) |
| `people/YYYY-MM.json` | slimmer rows `id,d,t,a,f,g,x` | Affiliations |
| `trends.json`, `status.json` | papers per tag per day; coverage reports | Trends, Status |

Affiliations on the site have the shape `{list, inst, by}`: `list` is the affiliation texts as written, `inst[i]` is the institution part of `list[i]` (from `institution()` in `pipeline/affiliations.py`), and `by[k]` lists the indexes into `list` for author `k`, or is null where the author could not be matched unambiguously. `{}` means the HTML marks none; `null` means no HTML version was read. In day files the field is `aff`, in search and people rows it is `f`; the pages map both to `p.aff`.

Keep it fast for a year of data (about 30,000 papers): per-day and per-month files only, never one file with the whole archive.

### Map of `app.js`

The file is in eleven sections, each opened by a `// ---------- name ----------` line:

1. **Constants and module state** (top of the file, without a header line): `FACETS`, `VIEWS`, `PAGE_SIZE` (50), `MAX_DAYS` (31), `GROUP_MAX_AUTHORS` (30), and a few variables that survive re-renders (`refocus`, `profileOpen`, `facetClosed`, `filtersOpen`).
2. **Small helpers**: `esc()` (escape every text from the data before it goes into HTML), `fold()` (accent- and case-free comparison), date formatting, `tagsOf(p, facet)`, `orgKeys(p)`, `load()` (fetch with a cache).
3. **URL state**: `PARAM_ORDER`, `readState()`, `href(changes)` (builds a link to the current view with some parameters changed; `null` removes one), `go(url)`, `instKey()` (the grouping key of an institution name).
4. **Filters**: `matches()`, `filtersHtml()` (the left column: one box per taxonomy facet, Listing, then `orgFilterHtml()` for Institution), `activeFiltersHtml()` (the removable chips).
5. **Paper pieces**: cards (`summaryCard`, `factsCard`), tag chips, authors with superscripts, `affHtml()` (the institutions line).
6. **Shortlist profile**: weights from −3 to +3 per tag and per keyword, kept in `localStorage` under `qpn.profile.v1`, never sent anywhere; `scorePaper()` ranks.
7. **Pages**: `setTitle`, `setTab`, `dayPage`, `searchPage`, `paperPage` (with `affSection`); a separate `trends` section then holds the Trends, Status and About pages.
8. **Several days**: `parseDays`, `datesPicker`, `datesPage`, `multiDayPage`.
9. **Affiliations and author groups**: `buildPeople()` (institutions, partners, author groups by union-find over co-authorship within the selected dates) and `peoplePage()`.
10. **Visit counting**: `viewKind()` and `countView()` (see below).
11. **Routing and events**: `render()` picks the page from the state and then calls `countView()`; then the delegated event listeners.

### URL parameters

All state lives in the address, so any view can be shared and reloaded. A new parameter must be added to `PARAM_ORDER` (which also fixes its position in links) and read in `readState()`.

| Parameter | Meaning |
|---|---|
| `paper` | paper page, by arXiv id |
| `page` | `dates`, `people`, `trends`, `status`, `about`; none means Daily or search |
| `q` | search terms |
| `day` | one announcement day (none means the latest) |
| `days` | several days: dates and `a..b` ranges, comma-separated; Daily then lists them together (up to 31); search and Affiliations accept any number |
| `view` | `facts` or `shortlist` (none means summaries) |
| `regime`, `layer`, `nature`, `research_area`, `application_area`, `impact_field`, `listing` | filter values, comma-separated tag ids |
| `org` | Institution filter: institution keys separated by `|` (a name can hold a comma) |
| `who`, `inst`, `author`, `group` | Affiliations page: search, one institution, one author, one author group |
| `facet`, `mode`, `as` | Trends page options |
| `n` | how many papers are shown on a long list (paging by 50) |

### Conventions in the code

- **Links, not handlers.** Navigation is a link built with `href()`. A click on a same-site `?…` or `./` link is intercepted and rendered without a page load; `data-keep` keeps the scroll position. Buttons carry `data-act="…"` and are handled in the click listener. A filter checkbox carries `data-facet` and `data-value` and goes through `toggleHref()`.
- **Focus after a re-render.** Give a control a stable `data-key`; set `refocus` to it before `go()` or `render()` and focus comes back to it.
- **Async pages.** Each page function gets `alive()`; check it after every `await` and return if it is false (the reader has moved on).
- **Facets.** Taxonomy facets come from `META.taxonomy`. `listing` and `org` are pseudo-facets that `tagsOf()` and `matches()` understand: OR within a facet, AND across facets, and each box counts papers among those the other boxes keep.
- **Paper objects differ by page.** Day entries are complete. Search and people rows are mapped from short field names in `searchPage()` and `buildPeople()`. Check which fields exist before using one in a shared function.
- **Never alter or invent data.** Show texts as they are in the records. When something is missing, say so plainly (see the "None shown" text on paper pages and "(not among these papers)" in the Institution box).
- **Styles.** Colours are CSS variables at the top of `style.css`, with a dark-mode block; each facet has `--f-<facet>`. The layout must work at 375 px wide: below 860 px the filter column becomes a "Filters" button, and the top menu wraps (`flex-wrap`), which at 375 px gives two rows.

### Visit counting

Visits to the live site are counted with GoatCounter (dashboard `jafanello.goatcounter.com`, readable by the maintainer only). No GoatCounter script is loaded: `countView()` sends each view straight to `https://jafanello.goatcounter.com/count`. `viewKind()` builds the path and the title from a fixed list of page kinds only, never from the address as typed or from `document.title` (which can still hold search terms or an author's name on a not-found page): the base path for Daily (any day), `?view=shortlist`, `?view=facts`, `?days`, `?search`, `?page=` one of trends, status, about, dates, people, and `?paper=<id>` when the id has the arXiv form (otherwise just `?paper`). Besides path and title it sends the screen width and, on the first view only, the referring web site without its query. Filters, search terms, the Institution choice, Affiliations sub-views and the shortlist profile are never sent; a filter change within a view is not counted again; the whole function is wrapped so that counting can never break a page. Nothing is counted on any other host, so a local preview never counts. The About page lists what is recorded; keep it true if the counting changes (it mentions the country, which assumes GoatCounter's location setting is on). GoatCounter's own `count.js` is deliberately not used: it always adds the full query string to each count.

### Adding a page or a menu entry

1. A page is chosen by the `page` parameter (or by `q`, `paper`, `days`, `view`). Add a branch to `render()` in the routing section and write the page function next to its peers; read any new parameter in `readState()` and list it in `PARAM_ORDER`.
2. Add the link to the `<nav aria-label="Sections">` block in `site/index.html` with a `data-tab` name (`data-nav` is only a marker; nothing reads it).
3. In the page function call `setTab('<that name>')`, so the menu highlights it (the Daily page highlights `shortlist` instead of `day` when `view=shortlist`). Call `setTitle()` for the browser tab.
4. If the page needs new data, add the file to `pipeline/build_site.py` (one file per day or per month), add a test in `tests/test_site.py` (its `record()` helper builds a minimal record), and update the table above and the build docstring.

### Checklist before publishing a site change

1. `uv run -q pytest -q -p no:cacheprovider` passes, and so does `uv run -q python score.py`. Both run again in the publishing workflow.
2. In the local preview, open and use: Daily, a filtered Daily URL after a reload, Select dates (`?days=2026-12-07,2026-12-09..2026-12-11`), Shortlist, a search, a paper page, Affiliations (overview, one institution, one author) and Trends. Watch the browser console for errors.
3. Check a phone width (375 × 812) and the page with the dark colour scheme if styles changed.
4. Where the page shows numbers, compare one or two with a count made directly from the files in `_site/data/` (a few lines of Python).
5. Have an independent reviewer read the diff before committing. The maintainer's working practice: the main session makes the change, and a subagent on a cheaper model (Sonnet; Haiku for trivial edits) reviews it. The change is ready when both agree.
6. Commit only the files of the change, named one by one (`git add site/app.js site/style.css …`), never `git add -A`: `git status` always lists four untracked spreadsheets in `gold/` that must not be committed. Never commit `_site/` or `work/` either. End the commit message with the co-author line the session is told to use. Commit and push only when the maintainer asks.
7. After `git push origin HEAD:main`, wait for the "Site" workflow run of that commit to succeed: `https://api.github.com/repos/jafanello/quantph-navigator/actions/runs?head_sha=<full commit sha>` (no sign-in needed). The workflow runs the tests and `score.py` first; if they fail, the build and the deployment are skipped and the live site keeps the previous version. Then open https://jafanello.github.io/quantph-navigator/. GitHub Pages lets browsers cache files for up to 10 minutes, so a just-pushed change may need a hard reload.

### Known small issues and open ideas

- On the search page, typing in the Institution box while results are still loading (a few seconds) loses the focus; the text is kept.
- The Institution box renders every institution of the page, hidden ones included. That is fine for a few thousand papers but should render only the visible rows if the archive grows far beyond that.
- Institution names are grouped by a fold of the written name, so the same institution written two ways ("Univ. of X", "University of X") counts twice. Grouping lives in `institution()` in `pipeline/affiliations.py` and `instKey()` in `app.js`; any change must keep the rule that a shown name is a text from the paper.
- Author groups link only papers with 30 authors or fewer, and authors are matched to affiliations only when the name match is unambiguous; both are deliberate.

## When something in the brief no longer matches reality

Stop, tell the maintainer, and update `PROJECT_BRIEF.md` once it is decided. Decisions in the brief carry their date; add the date to new ones in the same way. Keep `README.md` and this file in step with the brief.
