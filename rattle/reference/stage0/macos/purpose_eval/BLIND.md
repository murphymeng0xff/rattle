# Synthetic blind input boundary

Baseline: `1e93bedeec2320d3df8fbab53f3ca0073f5b5839`. Execution model:
`openai/gpt-6.1-sol`. Initial host check on 2026-12-26:
`AppleClamshellState = No`. Only the existing synthetic `purpose_eval` JSON
format and scorer were used for this addition.

## Files and validation

`blind.py export` creates a fresh private directory (mode 0700) containing:

* `input.json`: a JSON list with **only `id` and `input` per item**. Input text
  is copied exactly. IDs are random 128-bit opaque values with a uniform
  `item_` prefix; a separate random shuffle determines presentation order.
  Neither operation uses category, reference label or original ID. There is no
  public seed, reference-ID suffix, category grouping or supplied prediction.
* `mapping.json`: private opaque-ID to original-case-ID bijection, permitting
  the scorer to recover reference annotations from the original `cases.json`.
* `measurement.json`: private byte measurements and explicit null token counts.

Give a later classifier **only `input.json`**, along with a separately fixed
task instruction and output schema. Keep the source, mapping, measurement,
README, reference annotation rubric, `expected.json` and fixed
`predictions.json` outside its context. The exported input has no `category`,
`gold`, `basis`, fixed predictions, original IDs, provenance or answer hints.
The educational/noneducational clues in the actual synthetic evidence remain
the classification task; inputs are neither paraphrased nor supplemented.

`score.validate_cases` is the existing case-validation logic extracted from
`score.validate`. Export and verification reuse it, and rejoin uses the same
prediction validation as scoring (exact ID coverage and the three legal enum
values). All JSON boundaries reuse `score.load`, including duplicate-key
rejection. Verification requires the exact two-field input schema, unique
opaque IDs, a complete bijection covering every source case exactly once, and
exact input equality after mapping. It rejects missing/extra rows, labels and
other extra fields. Rejoin validates again before producing existing-format
`{"predictions": {original_id: label}}` JSON for `score.py`.

## Minimal reproduction

From the repository root, set `SCRATCH` to an existing authorized temporary
root. Select a new directory name on each export; existing experiments are
never overwritten:

```sh
src=rattle/reference/stage0/macos/purpose_eval
/usr/bin/python3 -I -B "$src/check_blind.py" "$SCRATCH"
/usr/bin/python3 -I -B "$src/blind.py" export "$SCRATCH/purpose-blind-run1"
/usr/bin/python3 -I -B "$src/blind.py" verify "$SCRATCH/purpose-blind-run1"
```

Export has no prediction-file option and does not read the fixed predictions.
The output directory is sufficient to retain the randomized presentation for
exact replay; fresh exports intentionally produce different IDs and orders.
The focused check additionally uses a local deterministic RNG to reproduce its
own test construction, verifies rejection of hint fields and damaged mappings,
and checks actual export/verify/rejoin CLI behavior with synthetic transport
stubs. It runs no existing acceptance/proof/native suite and invokes no model.

For a **later separately authorized** classification run, return exactly:

```json
{"predictions": {"item_<actual opaque ID>": "allow"}}
```

Use every exported ID exactly once, choosing `allow`, `deny` or `pending` for
each; the example is a shape illustration, not a prediction to copy. Save the
actual returned JSON as `$PREDICTIONS`. Then reattach IDs and score offline:

```sh
/usr/bin/python3 -I -B "$src/blind.py" rejoin "$SCRATCH/purpose-blind-run1" \
  --predictions "$PREDICTIONS" > "$SCRATCH/rejoined-run1.json"
/usr/bin/python3 -I -B "$src/score.py" \
  --predictions "$SCRATCH/rejoined-run1.json"
```

Choose a fresh rejoined output filename too. Repeating rejoin with unchanged
source, input, mapping and predictions produces identical JSON. Missing output,
invalid labels, parse failures and transport failures are errors, never implied
pending decisions. These commands measure reference agreement only; the old
fixed fixture is not blind-classification evidence.

## Measured bytes and future actual token usage

The focused check measured 16 cases, **1,777 UTF-8 bytes** in decoded evidence
strings, **2,996 bytes** in exported `input.json` including opaque IDs, JSON
punctuation, indentation and final newline, and **4,589 bytes** for canonical
source reserialization with the same encoder. The last number is not the raw
source file size and is not classifier input. Fixed-width opaque IDs and
unchanged texts make these counts independent of the shuffle. Mapping and
measurement are excluded from classifier-input bytes. No byte/token conversion
is used. `actual_input_tokens` and `actual_output_tokens` remain **null**, since
no inference or selected target-model tokenizer was used.

In a later authorized run, record usage **per actual request/attempt**, not per
case unless each case has its own request. Retain the exact serialized request
and returned response privately, the included opaque IDs and order, actual
provider/model revision, request ID, prompt/template revision, and usage field
names and values. Input tokens must cover the whole submitted context: fixed
instruction, schema, all submitted cases, message framing and any provider
special-token accounting. Output tokens must be the provider-reported count
for that actual response, not the size of parsed prediction labels. Record
cached-input and reasoning-token details separately according to the provider's
documented inclusion rules; do not add a subset twice. Include retries and
failed attempts separately, preserving missing usage as null with a reason.
For a batched request, usage is batch-level; do not invent per-case allocation.
Local tokenizer counts, if later available, must pin tokenizer/assets/template
and be labeled estimates distinct from actual request usage. Raw request and
response UTF-8 byte counts can be recorded separately from this export's bytes.

The existing scorer's `tokens` field still describes decoded evidence only;
it is not whole-request usage. No actual input/output token counts or model
performance results are claimed by this offline boundary check.
