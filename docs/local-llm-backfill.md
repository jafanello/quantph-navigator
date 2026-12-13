# Backfilling past papers with a local language model

Status: proposal, December 2026. Nothing here is built yet. It needs the maintainer's decisions listed in section 7 before any work starts.

## 1. Answer in short

Yes, it is feasible on a MacBook with 64 GB of unified memory, with three caveats:

- **Speed.** A mixture-of-experts model with about 3 billion active parameters reads one paper in roughly 45 to 90 seconds. A year of quant-ph (about 29,000 papers) then takes **two to five weeks of continuous running**. A dense 27–32B model is about three times slower. Reading abstracts only is about four times faster.
- **Quality is unproven.** A local model must pass the same gold-set bar as Haiku (85% agreement, F1 0.80) before any of its records are published. Section 5 is that test, and it costs nothing but machine time.
- **Savings are modest per run, large over time.** Haiku costs a little under one cent per paper, so about $250 for a year of papers. The real gain is that re-reading the whole archive after a taxonomy change becomes free.

Recommended setup: Haiku stays on the daily run; the local model does the backfill only; every record keeps the name of the model that wrote it.

## 2. What the pipeline already gives us

Most of the machinery exists and does not depend on Claude:

| Step | Reused as is | Change for the backfill |
|---|---|---|
| List | `pipeline/arxiv.py` (rate limits, user agent, no retry on 403) | New `list_range.py`: `list_day.py` only reads today's listing page |
| Download | `pipeline/fulltext.py` (HTML to text, references, affiliations, 60,000-character cap) | None for papers from December 2023 on. Earlier papers have no arXiv HTML version (see 6.3) |
| Classify | `pipeline/prompts/classify.md`, `taxonomy.yaml`, `schema/classifier_output.schema.json` | New `local_classify.py`: calls the local model instead of a Claude subagent |
| Validate | `pipeline/validate.py` (schema, closed tag lists, 15-word copy check) | Add a check that every headline number appears in the input text |
| Assemble | `pipeline/assemble.py --model <name> --effort <...>` | None. The model name goes into `classification.model` |
| Score | `score.py --records <folder>` | None |
| Site | `pipeline/build_site.py`, per-day and per-month files | None. About page text should mention the second model |

The record format needs no change. `classification.model` already records which model wrote each record.

## 3. The machine

### 3.1 Hardware budget

| Item | Size |
|---|---|
| macOS and other apps | 8–10 GB |
| Model weights (30B MoE at 8-bit, or 80B MoE at 4-bit) | 32–45 GB |
| KV cache for one 48,000-token request (30B MoE) | about 5 GB |
| Python pipeline | under 1 GB |

macOS lets the GPU wire about 75% of memory by default (48 GB on a 64 GB machine). To give it more:

```bash
sudo sysctl iogpu.wired_limit_mb=56000
```

The setting is lost at restart.

### 3.2 Model server

Run the model behind a local, OpenAI-compatible HTTP server on `127.0.0.1`. Nothing leaves the machine. Two options:

- **LM Studio** (MLX or GGUF models, headless `lms` command). Recommended: MLX is the fastest engine on Apple silicon, and the server accepts a JSON Schema in `response_format`.
- **llama.cpp `llama-server`** as a fallback. It accepts a JSON Schema per request, has prefix caching, and can run two requests in parallel (`--parallel 2`).

Ollama works too, but gives less control over context length and caching.

Settings that matter:

- **Context length 48k tokens.** One request holds the instructions and taxonomy (about 8,000 tokens) and up to about 62,000 characters of paper (25,000–32,000 tokens).
- **Prefix caching on.** The instructions and taxonomy are the same for every paper, so put them first and the paper last. Each paper then only processes its own text.
- **JSON-Schema decoding** with the schema `pipeline.schema.model_output_schema()` builds from `taxonomy.yaml`. The model cannot produce a tag outside the closed lists or a malformed file. `validate.py` still runs afterwards, because engines do not enforce every keyword (`maxLength`, `pattern`, `uniqueItems`) and the copy check is not a schema rule.
- **Temperature 0 to 0.2**, no "thinking" mode unless the bake-off shows it helps (it multiplies the output tokens by 3 to 10).

### 3.3 Candidate models

These were current in mid-2026. Newer ones may exist, so check before the bake-off. Prefer an Apache-2.0 licence, since the published summaries and tags are CC0.

| Model | Type | Memory | Expected speed | Role |
|---|---|---|---|---|
| Qwen3-30B-A3B-Instruct (2507), 8-bit | MoE, 3B active | ~32 GB | fast | first choice |
| Qwen3-Next-80B-A3B-Instruct, 4-bit | MoE, 3B active | ~45 GB | fast, tight fit | quality candidate |
| gpt-oss-20b | MoE, reasoning at "low" | ~13 GB | fastest | cheap baseline |
| Mistral Small 3.x (24B) or Gemma 3 27B | dense | 15–28 GB | about 3× slower | only if the MoE models fail the bar |

Models that do not fit or are too slow: gpt-oss-120b (weights alone about 63 GB), dense 70B models (they fit at 4-bit but run about 5× slower than a 3B-active MoE).

### 3.4 Keeping the machine running for weeks

- Plugged in, with sleep blocked for the duration: `caffeinate -dimsu -w <pid of the driver>`.
- Lid open, or an external display if the lid is closed.
- Expect some thermal slowdown on a laptop under constant load. A stand helps.
- Every step is resumable: an interrupted run continues where it stopped (already true for download and validation; the driver keeps this property).

## 4. Throughput estimate

Measured in this repository: the median full text is 73,000 characters, cut to 60,000; 95% of recent papers have an HTML version. Claude counts about 1.9 characters per token on this text; open-model tokenizers are similar.

| Per paper | 3B-active MoE, M4 Max | 3B-active MoE, M4 Pro or M3 Max | Dense 27–32B |
|---|---|---|---|
| New input to process (~27,000 tokens) | 25–40 s | 50–80 s | 90–140 s |
| Output (~1,000 tokens) | 15–20 s | 20–30 s | 50–80 s |
| **Total** | **~45–60 s** | **~70–110 s** | **~2.5–3.5 min** |
| **One year (~29,000 papers), around the clock** | **~15–20 days** | **~25–35 days** | **~2–3 months** |

These are estimates; phase 1 measures them. Ways to go faster:

- Lower the text cap for the backfill (for example 30,000 characters: introduction plus conclusion). This roughly halves the input time. The bake-off tells whether the tags suffer.
- Abstract-only reading: about 15–20 seconds per paper, one year in about a week, but no key facts beyond the abstract and lower confidence.

Download is not the bottleneck: at one page every 15 seconds, a year of papers takes about 5 days, and it runs alongside the model (section 5.2).

## 5. How the machinery fits together

### 5.1 Overview

```
MacBook (64 GB)
├─ LM Studio / llama-server  ── http://127.0.0.1:1234/v1 (model loaded, JSON Schema, prefix cache)
└─ python -m pipeline.backfill --from 2026-01-01 --to 2026-11-30
     1 list_range      arXiv API, 1 request / 3 s        → WORK/listing/DAY.json
     2 fulltext        arxiv.org/html, 1 page / 15 s     → WORK/input/<id>.md       (producer)
     3 local_classify  localhost only                    → WORK/model_out/<id>.json (consumer)
     4 validate        schema + copy check + numbers; one retry with the errors
     5 assemble        --model <local model id>          → data/papers, data/coverage
     6 per month       pytest, build_site check, commit to a backfill branch
                                 │
                                 ▼
             maintainer reviews and merges → "Site" workflow deploys
```

### 5.2 New code

All in Python, standard library only for the HTTP call, so no new dependency.

1. **`pipeline/list_range.py`**: builds `WORK/listing/DAY.json` for past announcement days, in the format `list_day.py` writes. Metadata comes from the arXiv API (`cat:quant-ph` with a submission-date window, which includes cross-lists). The announcement day is derived from the first version's submission time and arXiv's schedule (14:00 US Eastern cut-off, weekdays, holidays). It is checked against arXiv's own listing where one exists. Late cross-lists are the edge case to test.
2. **`pipeline/local_classify.py`**: for each paper ID,
   - builds the messages: a system part with the "Output format" and "Rules for each field" sections taken from `classify.md` at run time, plus `taxonomy.yaml`, and a user part with `WORK/input/<id>.md`. Taking the sections from `classify.md` keeps one source of rules, and the daily prompt is not edited;
   - posts to the local server with the JSON Schema, writes `WORK/model_out/<id>.json`;
   - runs the validator; if invalid, sends one retry with the error lines; if still invalid, leaves it for the failure list;
   - logs seconds, input and output tokens per paper.
3. **Number check in `pipeline/validate.py`**: every `headline_numbers[].value` must appear, as written or after removing spaces, in the input text. Smaller models invent or round numbers more often; this check is cheap and deterministic, and is worth keeping for Haiku too.
4. **`pipeline/backfill.py`**: the driver. One download thread and one classify thread connected by the input folder, so the model works while the next papers download. It processes one announcement day at a time, newest first, assembles each day, and at the end of each month runs the tests and the site build and commits `data/` for that month to the backfill branch. It stops at the first 403 from arXiv.
5. **Tests** for the message building, the response handling (with a fake local server), `list_range` date logic and the number check.

### 5.3 What stays the same

- The daily run, its prompt, its agent and its model.
- Only `pipeline/arxiv.py` talks to arXiv, at the same rates.
- Downloaded text stays in the working folder and is never committed.
- A paper without a valid output gets no record.

## 6. Plan

### Phase 0: decisions (maintainer)

The items in section 7.

### Phase 1: bake-off on the gold set (about one day of machine time)

1. Install LM Studio, download two or three candidate models.
2. Download the 100 gold papers again into a working folder (about 25 minutes at 15 s a page).
3. Write a first `local_classify.py` and run each model on the 100 papers, in a separate records folder per model.
4. For each model, record:
   - `score.py --records <folder>` for the six facets;
   - share of outputs valid at the first try, after the retry, and copy-check failures;
   - share of headline numbers found in the text;
   - seconds per paper and peak memory;
   - ten summaries read by a person next to Haiku's.
5. Repeat the best model with the text cut to 30,000 characters.

Pass: every facet at or above the bar, and no facet more than 3 points below Haiku's score (the margin the brief used for the Sonnet-to-Haiku decision). If no model passes, stop here: the backfill stays with Haiku or does not happen.

### Phase 2: build and test the driver (a few sessions)

`list_range.py`, the finished `local_classify.py`, the number check, `backfill.py` and the tests. Dry-run on five past days and compare their listings with arXiv's.

### Phase 3: pilot month (about two days of machine time)

Run one recent month (about 2,400 papers). Then:

- coverage and failure reasons per day;
- 30 random records checked by hand against their papers;
- site build time and data size with the extra month;
- push to the backfill branch, maintainer merges.

### Phase 4: the rest, one month per checkpoint

Newest first, so the most useful months arrive first. One commit per month. Papers that fail twice can, with the maintainer's agreement, go to Haiku through the existing `paper-classifier` agent (a few dozen per month, well under a dollar).

### Phase 5 (optional): before December 2023

arXiv has HTML versions only from December 2023. For older papers, either read the abstract only, or add a fallback to the ar5iv rendering in `fulltext.py` (a separate host with its own rules to read first).

## 7. Decisions needed before starting

1. **Model policy.** The brief says the backfill uses the `paper-classifier` agent (Haiku) for every paper. A local model needs that changed, for the backfill only.
2. **Scope.** The brief puts a backfill beyond 10 working days out of scope for version 1. How far back: one year, back to December 2023, or further?
3. **Mixed models on the site.** Records will name two models. Should the paper page or the About page say which model read a paper, with each model's gold score?
4. **Repository size.** Records average about 10 KB, so a year of papers adds about 300 MB to the repository. Acceptable, or shrink records (for example drop empty reference entries) first?
5. **The machine.** It is busy for weeks. Can it run unattended, and where do the commits go (a backfill branch merged by the maintainer is proposed)?

## 8. Risks

| Risk | Mitigation |
|---|---|
| Tags below the bar | Phase 1 gate; larger model; no publication if it fails |
| Invented or rounded numbers | Number check in the validator; empty list is allowed |
| Copied sentences | Existing 15-word check, retry with the error |
| Machine sleeps or overheats | `caffeinate`, resumable steps, run on mains power |
| arXiv blocks the client | Same polite client; stop at the first 403 |
| Taxonomy changes mid-run | Pin the version per run; records carry `taxonomy_version`; a later re-read is free |
| Wrong announcement day for old cross-lists | Check derived days against arXiv's listings in phase 2 |
