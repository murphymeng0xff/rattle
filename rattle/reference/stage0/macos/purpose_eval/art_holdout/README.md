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
