# quant-ph Navigator — project brief

quant-ph Navigator is a public website that, every working day, shows the new arXiv quant-ph papers already read, summarised and tagged, so a quantum computing scientist can decide in about five minutes what is worth reading.

The project is built by an AI coding agent (Claude Code) working with a human maintainer. This brief is the contract between them: it records the goal, the decisions and the constraints. Where reality contradicts it, the agent stops and asks the maintainer, and the brief is then updated.

## Goal

quant-ph receives about 130 new papers per working day (on 2026-12-11: 90 new submissions, 176 entries including cross-lists and replacements). Nobody can triage that by reading titles. The tool does the first pass: it reads each paper, assigns tags from a fixed taxonomy, writes a short summary, and presents the day as a filterable list. A small group of scientists uses it first; the wider community later.

The first version is judged on daily triage. The searchable archive is a by-product that grows as days accumulate.

## Why build it (what exists)

Nothing found does this. Use these as inspiration, not as dependencies:

- SciRate: community voting on quant-ph, no classification.
- Scholar Inbox, arxiv-sanity: personal recommenders trained on ratings, no topic taxonomy.
- alphaXiv: discussion layer on papers.
- sgogoeg/Arxiv_watch on GitHub: fetches chosen arXiv categories and publishes a dashboard to GitHub Pages. The closest architectural template; read it before designing.

## Deliverables

- A public GitHub repository containing the pipeline, the taxonomy, the data and the site.
- A GitHub Pages site built from that repository.
- A scheduled Claude task, running under the maintainer's Claude subscription, that produces each day's data and pushes it.
- A gold set of 100 hand-corrected papers and a scoring script.
- A README that lets someone else run their own copy.

## Decisions already made

| Decision | Choice | Why |
|---|---|---|
| Primary job | Daily triage | Useful from day one, needs no historical backfill |
| Visibility | A private repository on the maintainer's GitHub account while the project is being built; public repo and public site at checkpoint 6 (changed on 2026-12-11). Public since 2026-12-12: the repository is `jafanello/quantph-navigator` and the site is https://jafanello.github.io/quantph-navigator/ | Only public arXiv data and derived tags are involved, so going public later needs no clean-up |
| Working folder | The repository stays in its current synced folder for now; temporary working files go outside it through the `QPN_WORK` setting (decided on 2026-12-11) | Writing many small files into a synced folder timed out during checkpoint 1 |
| LLM access | A scheduled Claude Code agent on the maintainer's subscription. No API key anywhere. | The project has no API key and should not need one to be managed |
| Reading depth | Full text from arXiv's HTML version for every paper; title and abstract as fallback when no HTML exists | Tags such as fault-tolerant vs NISQ are often only clear from the body, and the reference list comes for free |
| Taxonomy | Fixed facets with closed value lists, versioned in the repo, approved by the maintainer before any classification. Free-text keywords per paper for what the facets miss | Closed lists make filters reliable and accuracy measurable |
| Accuracy check | Gold set of 100 papers: drafted by the strongest available model, corrected by hand by scientists in the field, then used to score the pipeline per facet | About one hour of reviewing time; gives a number to compare prompts and models |
| Connections | Light links in v1: cited papers resolved to arXiv IDs, a one-line "builds on / differs from" note, and the authors' other papers in the archive. Stored as paper, author and citation tables. | Author clusters computed on a few weeks of data are noise; the tables are already a queryable graph |
| Views | The site lets the reader switch between three views: key facts, shortlist, trends | See "The site" below |
| Author groups and affiliations | Author groups (authors joined by chains of shared papers within the selected dates; papers with more than 30 authors do not link authors) and institution partners are in scope. Community detection and an interactive graph view stay out. This revises the version 1 non-goal on author clustering (decided on 2026-12-12) | Added at the maintainer's request. Computed in the browser from the monthly search files, so no new kind of data file is loaded |
| Affiliations source | Taken from the author block of each paper's arXiv HTML version, only where it marks affiliations or addresses explicitly, copied as written; e-mail addresses and other text are never stored, and notes marked as affiliations ("Equal contributions.", "Corresponding author", correspondence notes, ORCID iDs) are dropped (decided on 2026-12-12) | arXiv metadata carries none; a sample of 100 papers had none |
| Licence | MIT for the code, CC0 1.0 for the data, the taxonomy and the generated summaries and tags (decided on 2026-12-12) | The code stays free to reuse, and the data carries the same terms as the arXiv metadata it is built on |

## Scope

### In (version 1)

- Intake: each announcement day's quant-ph new submissions and cross-lists. Cross-lists carry a flag and their primary category.
- Per paper: tags on every facet, a summary of two or three sentences in the model's own words, structured key facts, keywords, extracted references, the "builds on" note, and the affiliations marked in the HTML author block.
- Site: daily page, select-dates page, affiliations page, the three views, facet filters, keyword search over the archive, a status page.
- A backfill of the last 10 working days, which also supplies the gold-set papers.

### Out (non-goals for version 1)

- Replacements and later versions of a paper.
- Community detection and an interactive graph view. Author groups and institution partners were added to scope (decided on 2026-12-12).
- Backfill beyond 10 working days.
- Accounts, logins, comments, voting, any server or database service.
- Email or chat digests.
- Categories other than quant-ph.

Design the data so replacements and a longer backfill can be added later without re-reading papers.

## Taxonomy

The agent drafts the file and the maintainer approves it. taxonomy.yaml carries a version number. Each facet has a closed list of values, each value a one-line definition and one example paper. The full lists were proposed from these starting examples:

- Regime: fault-tolerant, NISQ / near-term, both, not applicable.
- Layer: hardware, algorithms / software, both, neither.
- Nature: application, pure theory, experiment, review / perspective, tooling / benchmark.
- Research area (multi-label): for example quantum algorithms, error correction and fault tolerance, compilation and architecture, hardware platform (by type), quantum simulation, quantum machine learning, cryptography and QKD, communication and networks, sensing and metrology, foundations, many-body physics, complexity and information theory, resource estimation.
- Application area (multi-label): for example chemistry, materials, optimisation, machine learning, search, cryptanalysis, finance, differential equations.
- Impact field (multi-label): for example drug design, batteries and energy, cybersecurity, materials, finance, logistics.

Every single-label facet needs an explicit "not applicable" value so the model is never forced to guess. Changing the taxonomy bumps its version and each record stores the version it was tagged with.

**Status: approved as version 1.0.0 on 2026-12-11**, together with the record schema. The approved text is `taxonomy.yaml`; `docs/taxonomy.md` and `docs/record.md` are the readable versions. Beyond the lists above, the approved file adds tie-break rules per facet, a "tooling / benchmark over experiment only when the tool is the contribution" precedence for Nature, one to three research areas per paper, and two research areas (molecular and chemical physics; field theory and gravity). Each record stores the arXiv abstract and the arXiv identifiers and DOIs found in the reference list; the citation text itself is not stored (see "Risks and fallbacks").

**Version 1.0.1, approved on 2026-12-11.** Only the Impact field changed, and no value was added or removed. A sector is tagged only when the abstract or the conclusions state that use, or when the system, data set or problem instance studied comes from it; a mention in the introduction alone does not count. Basic science (gravitational-wave astronomy, neuroscience, particle physics) is not a sector. A paper about a protocol for secure communication or data gets cybersecurity, including theory and security proofs, and telecommunications only when it deals with deployment on real links or networks. Clinical and healthcare uses go under other with "healthcare" in the keywords, and the drug-design definition no longer covers medical applications. A record stores the version it was tagged with; records tagged under 1.0.0 stay valid until they are re-run.

## The pipeline

Split the work so that everything deterministic is a script and only judgement goes to the model.

### Scripts (Python, tested)

- List the day's new and cross-listed IDs with metadata from arXiv. The day's IDs come from the listing page `arxiv.org/list/quant-ph/new`, which is ready hours before the RSS feed; the rest of the metadata comes from the API (decided on 2026-12-11; the RSS feed stays available as a fallback).
- Download each paper's HTML full text, strip it to clean text, extract the bibliography and resolve references to arXiv IDs or DOIs where they are explicit, and take the affiliations that the author block marks explicitly.
- Validate every model-written record against a JSON Schema generated from taxonomy.yaml. Reject values outside the closed lists.
- Compare processed IDs against the listing and report coverage.
- Build the site data and search index.
- Affiliations (`pipeline/affiliations.py`): the daily download takes them from the HTML page it already fetches, so it makes no extra request. Older records were backfilled with `fetch` (one HTML request every 15 seconds, resumable; about 2.5 hours for 581 papers) and `apply`. Records gain the optional field `affiliations`; the record schema version stays 1 because the field is optional (decided on 2026-12-12).

### Model work (the scheduled agent and its subagents)

- For each paper: tags, summary, key facts, keywords, "builds on" note, and a confidence flag per single-label facet.
- Classify each paper independently of the others. Fan out to subagents in small batches so the main session's context stays small; start with about 5 papers per subagent and measure.
- A record that fails validation is retried once, then written to the failure list. It is never published half-valid.

### Models

Reading and classifying the papers uses the cheapest current Haiku model (Haiku 5.5) at the lowest reasoning effort (`low`). This is fixed in `.claude/agents/paper-classifier.md`, which the daily run and the backfill must use for every paper; no paper is read by a more expensive model. (Changed on 2026-12-11 after checkpoint 1: the seat is billed in dollars, and Sonnet 5.5 measured about $13–18 per day. The earlier plan was to start with Sonnet 5.5 and switch to Haiku only if it scored within 3 points.)

Batches hold at most three papers and at most 130,000 characters of input per subagent (`pipeline/batch.py`), so each request stays under 100,000 tokens, where Haiku's lower price tier applies. Measured on 2026-12-11 with the lean agent: about half a cent to one cent per paper, so roughly $0.6 to $1.2 for a day of 120 papers.

Model choice, confirmed on 2026-12-11 at checkpoint 4: Haiku 5.5 at effort `low` stays. Under taxonomy 1.0.1 it scores, against the corrected gold set of 100 papers: regime 0.89, layer 0.89, nature 0.99 (agreement); research area 0.86, application area 0.87, impact field 1.00 (F1). The impact-field figure rests on 8 gold tags, and its rules were written after reading those same papers, so it overstates the accuracy on unseen papers. Re-reading all 581 backfill papers cost about $4, which matches the earlier estimate of under one cent per paper.

Draft the gold set with the strongest model available in the session. The gold set then scores the Haiku classifier against the acceptance bar. If it misses the bar, improve the prompt and the taxonomy definitions first; moving to a more expensive model or a higher effort needs the maintainer's approval.

### Canonical data

One JSON file per paper, human-readable and diffable, under data/papers/YYYY/MM/. Everything else (per-day index, author and citation tables, search index) is derived at build time and can be regenerated.

## Scheduling under a Claude subscription

The aim is a run every weekday morning (Central European time), finished by 07:00, with no personal computer switched on. arXiv announces Sunday to Thursday evening US Eastern time; confirm the schedule and pick the run time from it.

Run time, decided on 2026-12-11: about 03:30 CET, Monday to Friday. The listing page is usually updated around 02:00 CET, while the RSS feed is only rebuilt around 06:10 CET, too late for a 07:00 finish. On Monday 14 December 2026 the listing still showed Friday's day at 03:31, so the first scheduled run found nothing new and stopped; it was started again by hand that morning. Since then a weekday run that finds an already finished day waits and looks again every nine minutes until 05:30 CET (`pipeline/DAILY_RUN.md`, step 1).

Try these in order and stop at the first that works. The details below come from the Claude Code documentation as read on 2026-12-11; verify each before relying on it.

1. **Cloud scheduled task (/schedule).** Runs on a subscription login. On a Team or Enterprise plan an organisation owner must have enabled scheduled tasks. Needs the Claude GitHub App on the repo with push access. The cloud environment's network allowlist must include arxiv.org and export.arxiv.org. By default it pushes to a claude/ branch, so name the target branch in the task prompt and check the repo's branch rules. Commands time out after 2 to 10 minutes, so make the fetch step resumable or run it in the background.
2. **GitHub Actions with a subscription token.** A cron workflow running Claude Code headless, authenticated with CLAUDE_CODE_OAUTH_TOKEN from claude setup-token. No allowlist needed and a plain git step pushes. The token is tied to one seat and lasts one year.
3. **Desktop scheduled task on the maintainer's computer.** Last resort: it only runs while the app is open and the computer is awake.

Whichever mechanism runs, the daily task prompt lives in the repo as a file, so the schedule only says "follow pipeline/DAILY_RUN.md".

Mechanism in use, set up on 2026-12-12: the cloud scheduled task (option 1). It runs on weekdays at 03:30 Europe/Rome in a cloud environment whose network access is limited to the package managers plus `arxiv.org` and `*.arxiv.org`. The orchestrating session uses Sonnet 5.5; papers are read by Haiku 5.5 at low effort. No connectors are attached. A smoke test in that environment passed on 2026-12-12 (clone, tests, listing, three full texts, one classifier batch, dry-run push); the cloud commits as `Claude <noreply@anthropic.com>`. Not yet shown: a real push and a full day, first due on 2026-12-14.

Publishing, in use since 2026-12-12: `.github/workflows/site.yml` runs the tests and the gold-set score on every push to `main`, then builds the site and deploys it to GitHub Pages. The repository variable `PUBLISH_SITE` switches the deployment on. The scheduled run's push therefore updates the site without a further step.

## The site

Static, no server, hosted on GitHub Pages. The frontend stack is the agent's choice, with the reason stated; it must stay fast with a year of data (about 30,000 papers). In use: plain HTML, CSS and one JavaScript module, with no framework and no build step.

- Daily page: the day's papers, each with title, authors, tags, summary and links to the arXiv abstract and PDF. Previous and next day navigation.
- Filters: any combination of facet values. Filter state lives in the URL so a filtered view can be shared or bookmarked.
- Search: keyword search over titles, summaries, keywords and authors across the archive.
- Three switchable views:
  - Key facts: per paper, a compact table of main claim, method, hardware platform or code family, and headline numbers (for example qubit or gate counts) with the section they came from. A number that is not stated in the paper is left empty, never estimated.
  - Shortlist: a ranked "most relevant" list for the day. Rank in the browser from the tags, using a profile of facet weights and keywords that each reader sets and that is stored only in their browser. Ship a neutral default profile. This keeps every reader's interests out of the public repo.
  - Trends: papers per tag over time. Show it from the start; label it as preliminary until there are four weeks of data.
- Paper page: everything above plus cited papers (linked when they are in the archive), the authors' other archived papers, and the affiliations listed with numbers after author names.
- Select dates (added on 2026-12-12 at the maintainer's request): a page, linked from the top navigation next to "Daily", and a button on the daily page. It shows several announcement days or a date range together, with the same three views and filters. Papers are grouped under day headings, newest day first, 50 at a time with "Show more". The selection lives in the URL parameter `days`, for example `?days=2026-12-07..2026-12-09,2026-12-11`. Up to 31 announcement days are listed together. The search box and the affiliations page accept any selection, and search is limited to the selected dates when `days` is in the URL.
- Affiliations (added on 2026-12-12 at the maintainer's request): a page (`?page=people`) to find papers by institution, place or author name. Each institution has a page with its papers, the ways its affiliation is written, its authors and the institutions on the same papers. Each author has a page with their papers, affiliations, co-authors and author group. An author group is the set of authors joined by chains of shared papers within the selected dates; papers with more than 30 authors do not link authors, so one large collaboration does not merge everyone. Institutions come from the part of each affiliation that names the university, institute, laboratory or company. Authors are tied to affiliations by name, only when the match is unambiguous. Everything is computed in the browser from the monthly search files. Paper cards show the institutions under the authors.
- Status page: last run time, coverage, failures, taxonomy version, model used.
- State on the site that summaries and tags are AI-generated and may be wrong, with a link to report an error (a prefilled GitHub issue).

## Constraints

- No secrets in the repo, and no API key in the design.
- Do not republish full text. Store and show only metadata (arXiv metadata is CC0), the project's own summaries and tags, the affiliations as marked in the arXiv HTML author block (decided on 2026-12-12), and links back to arxiv.org. Downloaded full text is a temporary working file and is never committed.
- Be a polite arXiv client: use the API or OAI-PMH for metadata, no more than one request every three seconds on a single connection, a descriptive user agent without personal details. Read arXiv's API terms of use first. Pages on arxiv.org itself (the listing page and the HTML full text) are fetched at most once every 15 seconds, as its robots.txt asks; that is about 30 minutes for a day's papers (decided on 2026-12-11).
- Nothing internal in the repo: no employer name, no team member names beyond commit authorship, no description of internal projects or priorities.
- Summaries are written in the model's own words and never copy sentences from the paper.

## Acceptance criteria

- [x] taxonomy.yaml approved by the maintainer before any paper is classified. (Version 1.0.0, 2026-12-11; impact_field rules revised as 1.0.1 on the same day.)
- [x] Gold set of 100 papers exists, corrected by hand; score.py reports agreement per facet. (`gold/gold.csv`; scored on 2026-12-11.)
- [x] Bar, proposed before the first scores and then confirmed: at least 85% agreement on each single-label facet and F1 of at least 0.80 on each multi-label facet. (Confirmed on 2026-12-11.)
- [ ] For five consecutive working days the scheduled run finishes by 07:00 CET without human involvement.
- [ ] Coverage: at least 98% of the day's listed IDs have a valid record; the rest appear on the status page and are retried next run.
- [x] Every published record passes schema validation; a test proves an out-of-list tag is rejected. (All 581 records valid on 2026-12-12; `test_out_of_list_single_tag_rejected` and `test_out_of_list_multi_tag_rejected` in `tests/test_pipeline.py`. To be re-checked on the first scheduled runs.)
- [ ] On the site a reader can combine filters on three facets, copy the URL, open it in another browser and see the same result. (On 2026-12-12 a three-facet link reopened in a fresh page showed the same 13 papers as a direct count from the records; a second browser is still to be tried.)
- [x] The three views work and the shortlist profile survives a page reload. (Checked on the public site on 2026-12-12.)
- [x] A search of the repo finds no full text, no secrets and no internal information. (Files and history searched on 2026-12-12, before the repository was made public.)
- [ ] One full daily run's share of the plan's usage allowance is measured and reported to the maintainer.

## Working agreement

The agent decides alone: code structure, libraries, prompts, tests, site design details.

The agent asks the maintainer first: creating the GitHub repository and choosing the account or organisation; the first push; enabling Pages; creating or changing the scheduled task; installing the GitHub App; anything that changes the taxonomy after approval; any run expected to use a large share of the daily allowance.

Checkpoints, in order. Work stops at each and the result is shown to the maintainer:

1. Feasibility: which scheduling mechanism works on the maintainer's account; one day's listing fetched; ten papers classified end to end; measured tokens per paper and projected daily usage.
2. Taxonomy and record schema for approval.
3. Ten-day backfill classified; gold-set drafts ready for correction by hand.
4. Scores against the corrected gold set; model choice.
5. Site running locally with real data.
6. Repository public, Pages live, schedule on. (Reached on 2026-12-12.)

## Risks and fallbacks

- **Plan usage limits.** Full text for 130 papers a day is heavy. If checkpoint 1 shows it does not fit, fall back to two passes: abstract-only tags for every paper, full text only for papers matching a broad "quantum computing" filter. The maintainer is told before switching.
- **Scheduled tasks unavailable or restricted on the Claude plan in use, or the plan not allowed to connect to the GitHub repository.** Use the next mechanism in the list.
- **Single point of failure.** The feed depends on one subscription and one GitHub connection. Keep the classification step behind one small interface so a community deployment can later swap in an API-based classifier.
- **Missing or broken HTML full text.** Fall back to abstract, mark the record source: abstract and show that on the site.
- **Plausible but wrong tags.** The gold-set score, the per-facet confidence flag, the "report an error" link and re-scoring after every prompt or model change are the defences.
- **Reference extraction is messy.** Resolve only explicit arXiv IDs and DOIs in version 1. The raw reference strings are not stored: they are the papers' own wording, and the decision on 2026-12-12, before publication, was to keep only the identifiers.
- **Billing and publication.** The Claude seat used for the project is metered in dollars against a monthly limit, so costs are reported in dollars. The conditions for publishing the project openly were confirmed by the maintainer before checkpoint 6.
- **Affiliation coverage.** Affiliations come only from the author block of the arXiv HTML version, and only where it marks them explicitly. Coverage depends on how authors wrote their LaTeX, so some papers show none. Names written two ways count as two institutions. The backfill of the 581 papers published before 12 December 2026 finished on that day: 461 show affiliations, 92 have an HTML version that marks none, and 28 have no HTML version.

## First steps

1. Save the brief as PROJECT_BRIEF.md, initialise git locally, and read sgogoeg/Arxiv_watch and arXiv's API terms.
2. Run checkpoint 1 and report.
3. Draft taxonomy.yaml and the record schema for checkpoint 2.
