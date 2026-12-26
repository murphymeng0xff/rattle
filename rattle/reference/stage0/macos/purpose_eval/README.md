# Offline synthetic purpose-classification scoring exercise

## Scope and provenance

Baseline: `2cb6ab3e80bf11e53f35788c967bc059bd076445`.
Execution agent: `openai/gpt-6.1-sol` (configured model; no inference API
was called by this exercise). The pre-work host check reported
`AppleClamshellState = No` on 2026-12-26.

A targeted read of the existing macOS README, “Synthetic education policy
(two runtime inputs),” establishes that the native export consumes an already
classified purpose: 1 educational, 2 noneducational, 0 pending. It does not
classify content. Its app-7 outcomes are allow, deny and pending respectively.
This exercise uses those symbolic names; it never calls the export, replays
events, runs prior acceptance/proof suites, or connects to an actual device.

`cases.json`, `predictions.json` and `score.py` were already present as
untracked workspace material when this task began. Their contents were
reviewed and retained unchanged. This addition documents and checks that
small exercise, rather than claiming a new model run. All 16 text cases are
invented, with four each of clear education, clear noneducation, mixed purpose
and insufficient evidence. They contain no business records or real media.

## Annotation rubric

The `basis` field supplies a human-readable annotation rationale for every
case, tied only to its `input`. These are proposed reference labels reviewed
by the coding agent, **not independently human-validated ground truth**.
No second human annotator or agreement measurement was available.

* **educational / allow:** explicit instruction, a learning objective and
  practice or comprehension checking, without a competing stated purpose.
* **noneducational / deny:** an explicitly entertainment-only, decorative or
  promotional purpose, without instruction. “Deny” is this exercise's
  education-only policy label, not a general judgment of harmfulness.
* **mixed / pending:** material instructional and other purposes coexist;
  segment, viewing intent or dominance is unresolved. Mixed does not
  automatically mean deny.
* **insufficient / pending:** only a title, identifier or missing metadata is
  available. An educational keyword alone does not justify allow.

The input is the complete evidence unit. No URLs are fetched and no missing
transcript or intent is inferred. A real annotation round would require
independent human review and an explicit adjudication policy before using
these labels as an external benchmark.

## Independent fixed predictions

`predictions.json` is a separate, hand-authored, ID-keyed scoring fixture.
The scorer loads it independently and never derives predictions from labels.
It deliberately includes false allows, false denies and abstentions to
exercise each metric. “Independent” here means separate fixed data, **not**
blind annotator independence or a held-out model evaluation. No classifier,
model/API or tokenizer network request is involved.

## Reproduce

From the repository root, using only the Python standard library:

```sh
/usr/bin/python3 -I -B rattle/reference/stage0/macos/purpose_eval/score.py \
  --check rattle/reference/stage0/macos/purpose_eval/expected.json
/usr/bin/python3 -I -B rattle/reference/stage0/macos/purpose_eval/check.py
```

The first command compares the entire computed report with the checked-in
expected report, including per-case UTF-8 lengths and input-file SHA-256
digests. The second independently checks the known matrix, failure cases
and invariance under case ordering. Neither command writes output files.

### Fixed-fixture results (not model performance)

Rows are reference labels; columns are fixed predictions:

| Reference | allow | deny | pending | Total |
| --- | ---: | ---: | ---: | ---: |
| allow | 2 | 1 | 1 | 4 |
| deny | 1 | 2 | 1 | 4 |
| pending | 2 | 2 | 4 | 8 |

* **False allow:** 1/4 clear noneducational cases (N2), 25%.
* **False deny:** 1/4 clear educational cases (E2), 25%.
* **Pending predictions:** 6/16, including 4/8 correctly retained pending
  references and 2 clear cases left unresolved (E3, N3).
* **Premature decisions on pending references:** 2 allows (M2, U1) and
  2 denies (M3, U3), each 2/8. These are reported separately from the clear
  false-allow/false-deny denominators; neither is silently treated as correct.
* Exact three-way matches: 8/16. All four categories have the same fixture
  pattern: two correct, one of each other prediction label.

These numbers validate accounting only. They estimate neither accuracy nor
production risk for any model; the sample is tiny, balanced by construction,
and intentionally obvious. There is no confidence-interval or generalization
claim.

## Token collection protocol

The available isolated system Python was checked with
`importlib.util.find_spec` for `tiktoken`, `transformers`, `tokenizers` and
`sentencepiece`; all were unavailable. No tool was installed and no model
assets were downloaded. No suitable target-model tokenizer was established,
so token counts and the target model remain `null` in the report. The agent's
model identity above is not a measured classifier or tokenizer mapping.

The measured fallback is **1,777 UTF-8 bytes**, summing the decoded `input`
string for each case (per-case lengths in `expected.json`). JSON punctuation,
IDs, reference labels, rationales, fixture predictions, prompts and response
text are excluded. Bytes are not tokens, and no bytes-to-tokens estimate is
used. For a future local measurement, pin the target model, tokenizer version
and asset revision; encode each exact decoded input without implicit special
tokens, and separately report any prompt/template/special-token overhead.
Actual inference usage, cached-input usage, output tokens and reasoning-token
usage remain unmeasured and must come from a separately authorized real run.
