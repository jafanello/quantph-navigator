# Daily run

You are the scheduled agent that produces one day of quant-ph Navigator. Follow this file from top to bottom. It is the whole task: the schedule that started you says nothing more than "follow `pipeline/DAILY_RUN.md`".

The run takes about 45 minutes, most of it waiting for polite downloads from arXiv. It must be finished, pushed included, by 07:00 Central European time.

## What you do and what you do not do

You orchestrate. Scripts do everything deterministic, and `paper-classifier` subagents read the papers. You never read a paper yourself and never write or edit a classification.

- Do not change `taxonomy.yaml`, anything under `pipeline/`, `site/`, `tests/` or `gold/`, or any record of an earlier day that is already published. If one of them looks wrong, say so in your report and carry on.
- Do not commit anything outside `data/`. Downloaded full text lives in the working folder and is never committed.
- Do not fetch from arXiv yourself. Only the scripts talk to arXiv; they keep to its rate limits.
- Every paper is read by the `paper-classifier` agent (Haiku at low effort, fixed in `.claude/agents/paper-classifier.md`). Do not read papers with any other model or agent, and do not raise the effort.
- Keep your own context small: send long command output to a log file and look only at its last lines.

## Setup

Run every command from the repository root, which is called `REPO` below.

```bash
uv sync --quiet
```

Working files go to `REPO/work` (git-ignored), called `WORK` below. If the environment variable `QPN_WORK` is set, the scripts use that folder instead, and so must you.

Start from an empty working folder, so that files from an earlier day cannot leak into this run:

```bash
uv run python -m pipeline.clean
```

Skip that one command only when you are resuming a run that was cut off earlier today; the later steps then pick up where it stopped.

## Step 1: list the day

```bash
uv run python -m pipeline.list_day
```

One line of the output starts with the announcement date, for example `2026-12-11: page counts {...}`. Call it `DAY`. The listing is written to `WORK/listing/DAY.json`.

- If the command fails, wait five minutes and try once more. If it fails again, or if arXiv answers 403 at any point in the run, stop and report. Never retry a 403.
- If `data/coverage/DAY.json` already exists with `"coverage": 1.0`, that day is finished. arXiv may simply not have switched the listing to the new day yet: on Monday 14 December 2026 the 03:30 run still saw Friday's listing. So, unless it is Saturday or Sunday, wait for a new day:
  1. Run `TZ=Europe/Rome date`. If it is 05:30 or later, stop waiting: go to the last item of this list.
  2. Run `sleep 540` in the foreground with a 600000 ms timeout (nine minutes, under the ten-minute command limit).
  3. Run `uv run python -m pipeline.list_day` again. If it prints a `DAY` whose `data/coverage/DAY.json` is missing or shows less than 1.0, that is the new day: carry on from the next item of step 1 with it, and do not run `pipeline.clean` again. Otherwise go back to item 1.
  4. If `list_day` fails during this wait, the failure rule above applies once over the whole wait, not per attempt: after a second failure, stop and report. A 403 stops the run at once.
  5. If no new day came by 05:30, or it is Saturday or Sunday, the day is done (a holiday, or a second start on the same day; a second weekday start before 05:30 also waits, which is harmless). Skip to step 2, leave the finished `DAY` out of the later steps, and say in your report whether you waited and until when.
- If the listing holds more than 300 papers, stop and report. That is far above a normal day and would cost more than the owner has agreed to.

## Step 2: find earlier papers to retry

```bash
uv run python -m pipeline.pending
```

Each line of output is an earlier day and the papers that failed on it, for example `2026-12-10 2612.01234,2612.05678`. The command has rebuilt that day's listing in `WORK/listing/`. No output means nothing to retry.

The days to process are these days plus `DAY`. If there are none, stop here and report that there was nothing to do, including whether you waited for a new listing and until when.

## Step 3: download the full text

For `DAY`, and for each retry day with `--ids` set to its failed papers:

```bash
uv run python -m pipeline.fulltext WORK/listing/DAY.json --max-new 25 >> WORK/fetch_DAY.log 2>&1; tail -1 WORK/fetch_DAY.log
uv run python -m pipeline.fulltext WORK/listing/EARLIER.json --ids 2612.01234,2612.05678 --max-new 25 >> WORK/fetch_EARLIER.log 2>&1; tail -1 WORK/fetch_EARLIER.log
```

arXiv asks for 15 seconds between pages, so a day of 120 papers takes about 30 minutes. The command downloads in slices: it stops after 25 papers, about seven minutes, and its last line says how much is left, for example `slice done: 25 downloaded, 96 left to check`. Run it in the foreground with a ten-minute timeout, and run the same command again until that line ends with `0 left to check`. Do not run it in the background and wait: a machine that looks idle may be paused. The command skips papers it has already fetched, so a slice that is cut off loses nothing.

A paper without an HTML version is read from its abstract; the script handles that. If the log ends with `arXiv returned 403`, stop and report.

## Step 4: classify

For each day to process:

```bash
uv run python -m pipeline.batch WORK/listing/DAY.json
```

Each line of output is one batch: up to three paper IDs separated by spaces. Start one `paper-classifier` subagent per batch, at most ten at a time, with exactly this message (absolute paths, IDs from the batch line):

```
REPO=/absolute/path/to/the/repository
WORK=/absolute/path/to/the/working/folder
Paper IDs: 2612.01234 2612.01235 2612.01236
```

Each subagent answers with one line per paper, `<id> ok` or `<id> failed: <reason>`. Do not ask it for anything else.

When every subagent has answered, run the `pipeline.batch` command again. It lists only the papers that still have no valid output. Give those one more round of subagents in the same way. That second round is the only retry: whatever is still missing after it goes to the failure list in step 5.

## Step 5: assemble the records

For each day to process:

```bash
uv run python -m pipeline.assemble WORK/listing/DAY.json --model claude-haiku-5-5 --effort low --out data/papers --coverage data/coverage
```

The command writes one record per valid paper to `data/papers/YYYY/MM/`, never a half-valid one, and writes the day's coverage to `data/coverage/DAY.json`. It prints the coverage and one `FAILED` line per paper without a record. Failed papers are listed on the site's status page and are picked up by step 2 of the next run.

## Step 6: check and publish

```bash
uv run pytest -q
uv run python -m pipeline.build_site --out WORK/site_check
git status --short
```

- The tests must pass and the site must build. If either fails, do not push; report the error.
- `git status` must show changes under `data/` only. If anything else changed, do not commit it; say so in your report.

Then commit and push to `main`. Name the branch explicitly; do not push to any other branch.

```bash
git add data
git commit -m "Daily run DAY: N records, coverage P%"
git push origin HEAD:main
```

If the push is rejected because `main` has moved, run `git pull --rebase origin main` and push once more. Do not force-push.

The site rebuilds itself from the pushed data; you do not deploy anything.

## Step 7: report

End with a short report:

- the day, how many papers were listed, how many have a record, and the coverage;
- how many were read from full text and how many from the abstract only;
- failed papers with the reason, and earlier failures that were retried and how they ended;
- when the push happened in Central European time, and whether that was before 07:00;
- anything you were told above to mention.

Coverage below 98% is not a reason to hold the push: publish what is valid and say in the report which papers are missing.
