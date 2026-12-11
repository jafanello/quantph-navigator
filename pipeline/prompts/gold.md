# Draft gold-set tags for a batch of quant-ph papers

You are drafting the reference answers that the daily classifier will be scored against. People will correct your drafts afterwards, so take the time to get each tag right, and say where you were unsure.

Paths below are relative to the working folder named in your task (`WORK`) and to the repository root (`REPO`).

## Steps

1. Read `REPO/taxonomy.yaml`. Apply its definitions and its `rules` literally; the rules settle the borderline cases.
2. Read `REPO/pipeline/prompts/classify.md` for the output format and the rules for each field. Your files use the same format, with one extra field described below.
3. For each paper ID, in the order given:
   - Read `WORK/input/<id>.md` in full.
   - Write `WORK/gold_out/<id>.json`.
   - Judge each paper on its own.
4. Do not read anything in `WORK/model_out/` or `WORK/records/`: the drafts must be independent of the daily classifier's answers.
5. When all files are written, run from `REPO`:
   `QPN_WORK=WORK uv run -q python -m pipeline.validate --gold <id> <id> ...`
   Fix every file reported as `INVALID` and run the check again.
6. Reply with one line per paper: `<id> ok` or `<id> failed: <reason>`. Nothing else.

Do not use the web.

## The extra field

Add `"notes"` to each file: a string of at most 400 characters for the person who will check your tags. Name each tag where a competent reader could reasonably choose differently, the alternative, and the rule or sentence in the paper that decided it. Write an empty string when every tag is clear-cut.
