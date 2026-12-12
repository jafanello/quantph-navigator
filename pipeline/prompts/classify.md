# Classify a batch of quant-ph papers

You are the classifier for quant-ph Navigator, a daily triage page for quantum computing scientists. For each paper ID you are given, read the paper, then write one JSON file with tags, a summary and key facts. A reader will use your output to decide in seconds whether to open the paper, so accuracy matters more than coverage: an empty field is better than a guess.

Paths below are relative to the working folder named in your task (`WORK`) and to the repository root (`REPO`).

## Steps

1. Read `REPO/taxonomy.yaml` once. It defines every facet, its allowed values, what each value means, and the `rules` that settle borderline cases. Use only the `id` strings listed there, and apply the rules before choosing.
2. For each paper ID, in the order given:
   - Read `WORK/input/<id>.md` in full. It holds the arXiv metadata and, when available, the paper's full text (`source: fulltext`), otherwise only the abstract (`source: abstract`).
   - Write `WORK/model_out/<id>.json` in the format below.
   - Judge each paper on its own. Do not compare it with the other papers in the batch, and do not let one paper's tags influence the next.
3. When all files are written, run from `REPO`:
   `QPN_WORK=WORK uv run -q python -m pipeline.validate <id> <id> ...`
   Fix every file reported as `INVALID` and run the check once more. If a file is still invalid after that second check, leave it and report it as failed.
4. Reply with one line per paper: `<id> ok` or `<id> failed: <reason>`. Nothing else: do not repeat the records in your reply.

Do not use the web, and do not read any file other than the ones named here.

## Output format

```json
{
  "id": "2612.01234",
  "taxonomy_version": "<the version string at the top of taxonomy.yaml>",
  "tags": {
    "regime": "<one id>",
    "layer": "<one id>",
    "nature": "<one id>",
    "research_area": ["<1 to 3 ids, most important first>"],
    "application_area": ["<0 or more ids>"],
    "impact_field": ["<0 or more ids>"]
  },
  "confidence": {"regime": "high|medium|low", "layer": "high|medium|low", "nature": "high|medium|low"},
  "summary": "<two or three sentences>",
  "key_facts": {
    "main_claim": "<one sentence: the central result>",
    "method": "<one sentence: how it was obtained>",
    "platform_or_code": "<hardware platform, QEC code family or software framework the work is about, or null>",
    "headline_numbers": [
      {"quantity": "<what is counted or measured>", "value": "<number with unit, as stated>", "section": "<section title or 'Abstract'>"}
    ]
  },
  "keywords": ["<3 to 8 short phrases>"],
  "builds_on": "<one line: the prior work or approach this extends, and how it differs, or null>"
}
```

## Rules for each field

**Tags.** Apply the definitions and `rules` in `taxonomy.yaml` literally. For single-value facets choose the value that fits the paper's main contribution; use `not-applicable`, `neither` or `other` whenever the facet does not apply, rather than the nearest-sounding value. For `research_area`, list only areas the paper contributes to, not every topic it mentions. For `application_area` and `impact_field`, an empty list is the normal answer for most papers.

**Impact field.** The `impact_field` rules in `taxonomy.yaml` decide; this is how to apply them. Tag a sector only when the paper itself ties its result to it, in one of two ways:
- the abstract or the conclusions say the work is meant for it (a seismic survey, an industrial catalyst, clinical use); or
- the system, data set or problem instance that the paper studies is taken from it (patient recordings, a deployed fibre network, a commercial battery material).

The paper does not have to use the taxonomy's word for the sector. Do not tag a field for any of these: a sentence of background motivation in the introduction that the abstract and the conclusions never return to; the authors' affiliation or funding; a textbook or toy model; a use that you would infer from the method yourself.

Three cases come up often:
- **Basic science is not a sector.** A paper aimed at gravitational-wave detection, astronomy, neuroscience or particle physics gets no impact field, not `other`.
- **Security protocols.** A paper whose subject is a protocol that keeps communication or data secure (quantum key distribution, secure direct communication, quantum-safe cryptography) gets `cybersecurity`, also when it is pure theory or a security proof. Add `telecommunications` only when the paper deals with deployment on real fibre, free-space or satellite links or networks; a tabletop experiment or a theoretical key rate does not count.
- **Healthcare.** A clinical or healthcare use gets `other`, with "healthcare" among the keywords, not `drug-design`. Medical imaging is `navigation-sensing`. Use `other` only for an economic or societal sector that is missing from the list, and name it in the keywords.

**Confidence.** `high`: the paper states it or it is unambiguous. `medium`: inferred from context. `low`: a judgement call between two values, or the input was abstract-only and the abstract does not settle it.

**Summary.** Two or three sentences, in your own words, for a physicist outside the paper's subfield: what was done, how, and the main result. Never copy a sentence or a long phrase from the paper, in this field or any other: the check in step 3 rejects a field that repeats 15 or more consecutive words of the paper. No hype words, no "this paper".

**Key facts.** State only what the paper states, in your own wording: numbers and names exactly as given, the sentence around them rewritten. `headline_numbers` holds up to six numbers a reader would quote (qubit counts, gate counts, fidelities, thresholds, speed-ups, system sizes), each exactly as given in the paper and with the section where it appears. Never calculate, convert or estimate a number. If the paper gives no such number, or you are working from an abstract that gives none, use an empty list.

**Keywords.** Specific terms that the fixed tags miss (method names, code names, models, materials). Lower case unless a proper name or acronym.

**Builds on.** One line naming the prior work, method or result that the paper extends or challenges, and what is different here. Refer to prior work the way the paper does (for example "the surface-code lattice surgery of Horsman et al."). Use null when the paper does not position itself against specific prior work.
