# Arts synthetic holdout — teacher review required

These 12 independently authored text-only synthetic situations extend the 16
cases in `../cases.json`, using baseline
`39c53a020ab27f74ff47442e1774d19c53f24f56`. No real students, recordings,
video files, model calls, or external services are involved. These are **synthetic
reference annotations pending teacher review**, not established ground truth,
product rules, an age-rating standard, or approval decisions. They have not been
validated by teachers. Once inspected or used to tune a system, they should no
longer be described as an unseen holdout for that system.

## Targeted novelty review

The existing set covers fractions, grammar, botany and evaporation instruction;
racing, slapstick, promotion and decoration; mixed instruction/entertainment or
sales; and title-only/empty evidence. Its M2 drawing-technique/promotion example
already covers art mixed with sales, so this set does not add that scenario.
The new cases cover appreciation as observation instruction versus leisure,
instrumental rehearsal versus celebratory performance, and theatre skill or
emotional-expression instruction versus comedy entertainment. s11 tests arts
teaching and performance with unspecified viewing scope. s07/s12 specialize
missing evidence to performances; this deliberately shares the existing
insufficient-evidence category but supplies a new arts context. No claim is made
that every reasoning pattern is new. The checker also rejects exact input
duplicates against the original set.

| Cases | Contrast | Target grade |
| --- | --- | --- |
| s01/s02 | Geometric art appreciation: lesson versus relaxation | 2 |
| s03/s04 | Advanced art analysis, same task at different grade levels | 2 / 11 |
| s05/s06 | Instrumental coordination practice versus celebration | 7 |
| s07 | Instrumental title without content or purpose evidence | 7 |
| s08/s09 | Theatre expression lesson / comedy entertainment | 2 / 11 |
| s10 | Clear theatre instruction, unknown grade/content difficulty | Unknown |
| s11 | Mixed arts festival, unknown viewing scope | 7 |
| s12 | Performance listing without content or purpose evidence | 2 |

## Two separate axes

* `cases.json`: `category`, `gold`, and `basis` are **purpose-only** references.
  `allow`/`deny`/`pending` retain the existing offline scorer's vocabulary solely
  for compatibility: educational / noneducational / unresolved purpose. They do
  not authorize or reject content in the product. In particular, `deny` here does
  not mean harmful, age-inappropriate, or devoid of artistic value.
* `grade_references.json`: independent `suitable` / `unsuitable` / `insufficient`
  references for the described grade, task difficulty, content and support.
  There is no conversion from grade fit to purpose. s03 is educational but a poor
  grade fit; s02/s06/s09 are entertainment but a suitable grade fit. s10 has clear
  educational purpose but insufficient grade evidence; s11 has unresolved purpose
  but a suitable grade reference. These are local hypotheses for teacher review,
  not universal claims about children or grade bands.

All `input` strings contain only scenario evidence, including the intended grade
when known. They contain no reference labels, annotation rationales or source
IDs. Source IDs are neutral sequential keys, not category or answer codes. The
existing blind exporter emits exactly `id` and `input`, replacing source IDs with
opaque shuffled identifiers. Keep references, mapping, fixture predictions and
reports out of any eventual model context. Scenario statements of intent are
task evidence; the separately authored `basis` is never exported.

## Offline reproducibility and retained artifacts

From `purpose_eval`, with a new output directory under the already authorized
temporary parent:

```sh
python3 art_holdout/check.py --output /var/folders/7r/z_ly3lz52yb0y4cl3drmxsdr0000gn/T/opencode/art-holdout-smoke-1
python3 art_holdout/check.py --output /var/folders/7r/z_ly3lz52yb0y4cl3drmxsdr0000gn/T/opencode/art-holdout-smoke-2
```

The check reuses `blind.py` export/verify/rejoin and `score.py` purpose scoring,
scores grade fit separately, runs the seeded experiment twice and compares all
artifacts. It rejects extra reference fields, changed input containing a
rationale, answer-coded IDs, incomplete grade predictions and cross-axis labels.
`input.json` is a retained text preview of the blinded input; the other artifacts
are private evaluation data. No existing app preview is modified or stopped.

`fixed_predictions.json` is a deliberately constant, synthetic plumbing fixture:
all purpose predictions are `pending`, all grade predictions `insufficient`.
Expected purpose references are 6 educational, 3 noneducational and 3 unresolved;
grade references are 8 suitable, 1 unsuitable and 3 insufficient. Each axis has
3/12 exact fixture matches. This is **not a model result or an accuracy claim**.
Actual tokens, latency and model performance remain unmeasured. Seeded smoke IDs
are reproducible and are not a secrecy mechanism.

For a later genuinely shuffled export, the unchanged existing tool accepts:

```sh
python3 blind.py export /var/folders/7r/z_ly3lz52yb0y4cl3drmxsdr0000gn/T/opencode/art-holdout-fresh --cases art_holdout/cases.json
python3 blind.py verify /var/folders/7r/z_ly3lz52yb0y4cl3drmxsdr0000gn/T/opencode/art-holdout-fresh --cases art_holdout/cases.json
```

Only pass the exported `input.json` to a future evaluator, never this README or
the mapping/reference files. No future model evaluation is performed by these
commands. A teacher should review purpose, grade fit and supporting assumptions
independently before any substantive use; no product integration is included.

## Blinded teacher questionnaire and independent review entry point

`review.py` adds offline preparation, strict answer validation and pairwise
agreement reporting. The existing `blind.py` already covers opaque identifiers
and private mappings, so its exporter and verifier are reused unchanged. The
existing scorer assesses predictions against references, not independent
annotations; it is deliberately not used to decide which reviewer is right.
No teacher has been contacted and no real teacher answers are included.

First use a fresh blind export as above, or reuse its existing `input.json` and
private `mapping.json`. A preparer runs:

```sh
python3 art_holdout/review.py export /var/folders/7r/z_ly3lz52yb0y4cl3drmxsdr0000gn/T/opencode/art-holdout-fresh /var/folders/7r/z_ly3lz52yb0y4cl3drmxsdr0000gn/T/opencode/art-teacher-packet
```

The output directory must be new. Give each reviewer **only** its
`questionnaire.json` and a separate copy of `blank_answers.json`. The
questionnaire contains exactly the synthetic scenario inputs, existing random
opaque IDs and generic two-axis annotation guidance in Chinese. No source IDs,
reference labels, annotation rationales, mappings or other reviewers' answers
are exported. Preparation verifies the blind export against its private mapping;
the validation/comparison entry points need only the public questionnaire and
submitted answers. They do not load the case references or mapping. The supplied
guidance is generic, not an item-specific hint or an answer key.

Fill each template row's `purpose` with one of `educational`, `noneducational`,
`mixed`, `insufficient`, and `grade` with one of `suitable`, `unsuitable`,
`insufficient`. These are independent axes. Do not enter the legacy scorer's
`allow`/`deny` vocabulary here. Keep the opaque `id` unchanged. Every item must
have exactly one completed row with both labels; a `null` or missing label is
incomplete, whereas `insufficient` is an explicit substantive annotation. The
file format is `{"answers": [{"id": "<opaque ID>", "purpose": "<label>",
"grade": "<label>"}, ...]}`. No reviewer names or personal data are required.

Validate independently completed `left.json` and `right.json`, then compare:

```sh
python3 art_holdout/review.py validate /var/folders/7r/z_ly3lz52yb0y4cl3drmxsdr0000gn/T/opencode/art-teacher-packet/questionnaire.json /var/folders/7r/z_ly3lz52yb0y4cl3drmxsdr0000gn/T/opencode/left.json
python3 art_holdout/review.py validate /var/folders/7r/z_ly3lz52yb0y4cl3drmxsdr0000gn/T/opencode/art-teacher-packet/questionnaire.json /var/folders/7r/z_ly3lz52yb0y4cl3drmxsdr0000gn/T/opencode/right.json
python3 art_holdout/review.py compare /var/folders/7r/z_ly3lz52yb0y4cl3drmxsdr0000gn/T/opencode/art-teacher-packet/questionnaire.json /var/folders/7r/z_ly3lz52yb0y4cl3drmxsdr0000gn/T/opencode/left.json /var/folders/7r/z_ly3lz52yb0y4cl3drmxsdr0000gn/T/opencode/right.json
```

Comparison prints separate `purpose` and `grade` objects containing
`agreement_count`, `disagreement_count`, `denominator` and `disagreements` (opaque
ID plus each side's label). Both denominators include all validated items,
including `insufficient`; matching is by ID and independent of answer row order.
An incomplete, duplicate, unknown-ID or invalid-label submission fails instead
of silently reducing a denominator. Agreement is not correctness. No winner,
merged label, adjudication or reference update is produced. Disagreements remain
for later human discussion outside this tool. Export never overwrites an
existing packet; validation and comparison only read their inputs.

Reproduce a **synthetic**, reference-independent double-fill check locally:

```sh
python3 art_holdout/check_review.py /var/folders/7r/z_ly3lz52yb0y4cl3drmxsdr0000gn/T/opencode/art-holdout-fresh /var/folders/7r/z_ly3lz52yb0y4cl3drmxsdr0000gn/T/opencode/art-review-smoke-1
```

This retains a clean `packet/` separately from generated synthetic answer files,
negative-test artifacts and `synthetic_disagreement_report.json`. The two
synthetic answers cycle labels by shuffled row position, never by input content
or reference answer. Expected purpose agreement is **10/12**, with 2 disagreement
items; expected grade agreement is **9/12**, with 3 disagreement items. Repeated
comparison is identical, and all original reference files remain byte-for-byte
unchanged. These numbers demonstrate transport and reporting only, not actual
teacher agreement or model performance. Generated questionnaires and answer
files stay in the authorized temporary directory and are not repository inputs.
