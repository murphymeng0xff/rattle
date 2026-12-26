# Offline synthetic purpose-classification scoring exercise

For minimal opaque-ID classifier inputs, private scoring mappings, focused
verification and per-request token accounting, see [Blind export](BLIND.md).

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

## ID-keyed native replay follow-up

Baseline: `c9cb026b779dde1e0f96e267d8403aaf009ebc10`. Execution model:
`openai/gpt-6.1-sol`; the pre-work host check returned
`AppleClamshellState = No`. This follow-up links the retained, previously
validated ARM64 export into the small `native.c` transport and calls the
existing `education` decision function. It does not regenerate Rattle/AnTT
output or run earlier acceptance/proof suites. No model/API, business data,
application integration, or external device is involved.

`replay.py` reuses `score.py` for validation and reference-label accounting.
Fixed prediction labels map to purposes independently of the reference label:
allow -> 1, deny -> 2, pending -> 0. Sorted sample IDs determine transport
order, and returned bytes are reattached to those same IDs. Reversing both
case order and prediction insertion order is checked. The C host contains
no policy branches: every complete pair calls the existing exported ABI
`uint8_t education(uint8_t app, uint8_t purpose)` from `education.h`.

### Minimal reproduction

On an Apple Silicon macOS host with the existing Apple command-line tools,
set `ASSEMBLY` to the retained validated `education/generated.s` and `SCRATCH`
to an existing authorized temporary root. Each output directory must be new:

```sh
/usr/bin/python3 -I -B rattle/reference/stage0/macos/purpose_eval/replay.py \
  "$ASSEMBLY" "$SCRATCH/purpose-native-run1"
/usr/bin/python3 -I -B rattle/reference/stage0/macos/purpose_eval/replay.py \
  "$ASSEMBLY" "$SCRATCH/purpose-native-run2"
cmp "$SCRATCH/purpose-native-run1/report.json" "$SCRATCH/purpose-native-run2/report.json"
```

The driver pins assembly SHA-256
`6e38420d8ea2c7687d637ed7a4fbfa9bd103567e4e8477d37d91a81362a6598b`
and requires adjacent `main.rt` to match the current `education.rt` exactly.
It verifies ARM64 Mach-O format, the defined `_education` symbol, a direct
`bl _education`, and unchanged assembly/executable hashes. Lid checks run
before and after native execution; the reused build helper monitors the lid
while tools run. Reports contain source hashes and IDs, not local paths.
Build products, disassembly and logs stay in the new scratch directory.
The generated assembly is a local prerequisite, not a tracked build artifact.
If no retained export is available, the existing generation entry below supplies
both `generated.s` and its adjacent `main.rt` from the current `education.rt`.

### Fresh generation and replay

Verified from baseline `985ed3c15df2a4a688c5ab2fbdc3c52bb3c315e6` on
2026-12-26 by `openai/gpt-6.1-sol`, with `AppleClamshellState = No` throughout.
The existing commands suffice; no generator or replay changes are required.
Set `ANTT` to an existing native AnTT executable and `SCRATCH` to an existing
authorized temporary root. From the repository root, choose two output names
that do not already exist:

```sh
src=rattle/reference/stage0/macos
for run in fresh-purpose-run1 fresh-purpose-run2; do
  /usr/bin/python3 -I -B "$src/test.py" --emit-education \
    "$ANTT" "$SCRATCH/$run" || break
  /usr/bin/python3 -I -B "$src/purpose_eval/replay.py" \
    "$SCRATCH/$run/education/generated.s" "$SCRATCH/$run/native" || break
done
cmp "$SCRATCH/fresh-purpose-run1/education/generated.s" \
    "$SCRATCH/fresh-purpose-run2/education/generated.s"
cmp "$SCRATCH/fresh-purpose-run1/native/report.json" \
    "$SCRATCH/fresh-purpose-run2/native/report.json"
```

`test.py --emit-education` creates a new output tree, copies the current source,
exports the pinned Apple backend revision recorded in `test.py`, and evaluates
its `Probe` with AnTT to render ARM64 assembly. It does not run the default
acceptance cases or a proof suite. Each replay above uses its own freshly
generated export and source; neither depends on a prior run's artifacts.
The existing replay hash pin remains enforced.

Both fresh runs produced the assembly hash documented above and byte-identical
reports with SHA-256
`cfe801a3b23215030f0101610d871d53fd3548e6082fe84c3b90b2855f9cd824`.
Policy-versus-prediction differences were **0/16**; all **6/6** pending inputs
(`E3`, `M1`, `M4`, `N3`, `U2`, `U4`) remained code 3. The eight ABI boundaries,
ID-order invariance, empty/truncated transport and saved scoring checks passed.
The prediction-versus-reference differences and limitations below still apply;
this establishes reproducible generation and native policy fidelity, not
classification accuracy or real playback enforcement.

## External synthetic output boundary

Follow-up baseline: `5855b4c3cbe41ed57f227f2a80176826e21672c6`.
Execution model: `openai/gpt-6.1-sol`; the initial host check returned
`AppleClamshellState = No` on 2026-12-26. This change reuses `score.load`,
`score.validate` and `score.score` for both scoring and replay. No classifier
or model/API is called. The existing saved report remains unchanged.

A later separately authorized classification experiment can save its complete
synthetic outputs in the existing ID-keyed document format:

```json
{
  "predictions": {
    "E1": "allow",
    "N1": "deny",
    "M1": "pending",
    "U1": "pending"
  }
}
```

This four-ID example requires a matching four-case input document; when using
the checked-in 16 cases, include all 16 IDs exactly once. The only accepted
prediction enums are `allow`, `deny`, `pending`; do not submit numeric ABI
codes, category strings, nulls, exceptions or transport errors as predictions.
Cases retain their existing `id`, `category`, `gold`, `input` and `basis`
fields. IDs and text fields must be nonempty strings. Categories are
`educational`, `noneducational`, `mixed`, `insufficient`, with gold labels
`allow`, `deny`, `pending`, `pending` respectively.

Set `CASES` and `PREDICTIONS` to authorized local synthetic JSON files,
`ASSEMBLY` to the validated export described above, and `SCRATCH` to an
existing authorized temporary root. From the repository root:

```sh
src=rattle/reference/stage0/macos/purpose_eval
/usr/bin/python3 -I -B "$src/score.py" \
  --cases "$CASES" --predictions "$PREDICTIONS"
/usr/bin/python3 -I -B "$src/replay.py" \
  "$ASSEMBLY" "$SCRATCH/external-purpose-run1" \
  --cases "$CASES" --predictions "$PREDICTIONS"
/usr/bin/python3 -I -B "$src/replay.py" \
  "$ASSEMBLY" "$SCRATCH/external-purpose-run2" \
  --cases "$CASES" --predictions "$PREDICTIONS"
cmp "$SCRATCH/external-purpose-run1/report.json" \
    "$SCRATCH/external-purpose-run2/report.json"
```

Replay validates the supplied documents before creating its output directory,
compiling or calling native code. It keeps the assembly/source pins, ID-order
checks, ABI boundaries and empty/truncated transport checks. The pending
preservation check uses the supplied prediction count rather than the saved
fixture's six pending values. `checks.saved_reference_scoring` is true only
when both built-in fixture paths are used; external files are scored against
their supplied annotations rather than compared to the built-in expected
report. Source digests identify the exact input documents. The report's
`fixture scoring only; no model performance measured` marker is deliberately
retained for this synthetic-only workflow.

### Diagnostics and interpretation

* The shared JSON loader rejects duplicate object keys, including repeated
  prediction IDs, instead of retaining the last occurrence. Repeated case IDs
  also fail explicitly. Once a producer has overwritten a duplicate before
  serializing JSON, that lost history cannot be detected by this consumer.
* Missing fields, wrong types and illegal enums produce field/ID-specific
  diagnostics. An ID mismatch lists missing and unknown IDs separately.
  Invalid input exits the CLI with status 2 and no scoring report; replay
  does not create artifacts or invoke native code for such input.
* `mixed` and `insufficient` remain separate annotation groups in
  `category_prediction_counts`, while both may legitimately require `pending`.
  A prediction of `pending` alone does not identify which semantic reason the
  classifier intended. Missing output or malformed output is a technical
  failure, never an implicit `pending`, `allow` or `deny`.
* Native count/code/transport failures are technical errors, distinct from
  reference-label disagreement and policy-versus-prediction disagreement.
  Preserve and unsupported ABI outcomes remain separate from pending.
  This boundary establishes no actual product default.

### Focused validation for this change

Run the two offline commands in “Reproduce” above. `check.py` now covers valid
external scoring, missing/unknown/duplicate IDs, missing fields and invalid
enums/types, raw JSON duplicate keys and malformed JSON, CLI exit diagnostics,
and rejection before replay transport. A synthetic in-process callback checks
ID correlation and a changed pending count (14/16), and deliberately short or
unknown-code callback results must fail. That callback is a transport stub,
not a native execution or classification measurement. The existing saved
16-case report is still checked byte-for-byte at the JSON-value level.
No old acceptance/proof suite or fresh compiler generation is needed for
these focused checks. The external native commands above are reproduction
instructions; this follow-up does not claim a new native execution.

### Separate results and boundaries

* **Prediction versus reference annotation:** 8/16 exact matches; differences
  E2, E3, N2, N3, M2, M3, U1, U3. False allow N2 is 1/4 clear negative cases;
  false deny E2 is 1/4 clear positive cases. E3/N3 remain unresolved. M2/U1
  are premature allows and M3/U3 premature denies on pending references.
  As documented above, these reference annotations are proposed agent-reviewed
  labels, not independently human-validated ground truth; human-label error
  rates cannot be established from this fixture.
* **Policy output versus input prediction:** 0/16 differences. All six pending
  predictions remain native code 3 (pending), independently of the reference
  annotation. Policy fidelity does not repair any prediction-label error.
* **Eight ABI boundaries:** app 7 with purpose 0/1/2 returns 3/0/1;
  purpose 3/255 returns 4 (unsupported). App 0 with purpose 0, app 9 with
  purpose 1, and app 255 with purpose 255 return 2 (preserve). Preserve,
  unsupported and pending remain separate; none becomes a product default.
* Empty input makes no call/output; a truncated byte pair exits 5 without a
  decision. Each replay also matches the saved reference scoring report.

Two clean runs on 2026-12-26 passed all checks and produced byte-identical
`report.json` files with SHA-256
`cfe801a3b23215030f0101610d871d53fd3548e6082fe84c3b90b2855f9cd824`.
This checks
synthetic ID correlation and the existing native policy only: no classifier
quality, independent human annotation, asynchronous timing, actual playback
enforcement, or product default policy is established.

## Fresh external-CLI and same-binary validation

Baseline: `4d4751fd340bbb3d96436e44b883c3910b1dd857`, checked on 2026-12-26
with configured execution model `openai/gpt-6.1-sol` and
`AppleClamshellState = No`. Two fresh generation trees passed the focused
check below. No integration or policy defect was found; the addition is a
reproducible validation driver, with no scorer, replay or generator changes.

Set `ANTT` to the existing native executable and `SCRATCH` to an existing
authorized temporary root. Choose output names that do not already exist:

```sh
src=rattle/reference/stage0/macos
for run in external-cli-fresh1 external-cli-fresh2; do
  /usr/bin/python3 -I -B "$src/test.py" --emit-education \
    "$ANTT" "$SCRATCH/$run" || break
  /usr/bin/python3 -I -B "$src/purpose_eval/check_external_native.py" \
    "$SCRATCH/$run/education/generated.s" "$SCRATCH/$run/verification" || break
done
cmp "$SCRATCH/external-cli-fresh1/verification/external1/report.json" \
    "$SCRATCH/external-cli-fresh2/verification/external1/report.json"
```

The driver reuses the saved scoring check, focused offline checks and actual
`replay.py --predictions` CLI. It writes a separate synthetic prediction file:
E1 is allow, N1 is deny, and all other IDs are pending. It executes the external
CLI twice, checks identical reports and compares their scoring with the actual
`score.py --predictions` output. It then sends both original and replacement
predictions through **one unchanged native executable**, using the existing
ID-keyed replay adapter. Native outputs change exactly at E2, E4, M2, M3, N2,
N4, U1 and U3; policy mismatches are 0/16 for both inputs, and pending is
preserved at 6/6 and 14/14 respectively. The repeated external reports have
SHA-256 `49dd0079abe9fe1c2c30e71ce39e857c718237646071cc0ccaf4f8c244c4c007`.
The checked executable hash was
`330e82f5ce3b6c8a3abeab081658f92bd328d62b84b06722c10188808ea9f39b`;
linker/toolchain differences can change that hash, so it is recorded rather
than used as a cross-host pin. The existing assembly pin remains enforced.

Eight additional CLI rejection checks cover duplicate JSON IDs, missing IDs,
malformed JSON and a null label through both scoring and replay. Replay is
given a nonexistent assembly path and must exit 2 without creating its output
directory: rejection therefore precedes assembly access, compilation and policy
execution. Existing focused checks cover other enum/type/field/ID failures.
Each native CLI replay also retains the eight ABI boundaries, ID-order checks,
empty/truncated transport checks and lid checks. Reports, synthetic replacements,
diagnostics and native products stay in scratch; an interrupted run is retained
and requires a new output name when retried.

This demonstrates deterministic synthetic transport and policy fidelity only.
It does not measure a classifier, annotation correctness, model/API behavior,
business data, real devices or playback enforcement. Generation uses only the
existing emit entry; no old acceptance or proof suite is run.
