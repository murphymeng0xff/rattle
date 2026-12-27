# Optional synthetic grade-fit gate

Baseline: personal fork `murphymeng0xff/rattle`, branch `rattle-stage0-macos`,
`17e440bf2fec9c282ab286220feacf1067710f5e` (also verified remotely before push).
Work on 2026-12-27 used configured model `openai/gpt-6.1-sol`; initial measured
`AppleClamshellState = No`. All edits, generated code and tests were in an
independent detached worktree under the existing authorized scratch parent.

## Targeted reuse and meaning

The existing `approval_permit` already requires explicitly established approval,
current request matching and normalized purpose-policy allow. `ApprovalDemo`
already manages fixture decisions, revocation, retry and stale request rejection.
The arts holdout already has independent purpose and grade references and a
blinded two-axis review entry point. None needs replacement.

`approval_grade.rt` adds only `approval_grade_permit(approved, current_match,
policy_allowed, grade_suitable)`. It calls the existing three-condition export
when and only when the fourth normalized byte is exactly 1. Every input has the
same strict established-condition convention: 1 is explicitly true, 0 is
false/absent, 2–255 are unknown/noncanonical and non-permitting. Grade 0 includes
explicitly unsuitable; an absent optional Swift grade input maps to 0. No
truthiness, purpose-to-grade inference or reference-label adapter is present.

The optional Swift overload `simulatedPermit(for:gradeSuitable:)` first calls
the existing native three-condition path for that request, then sends three
established flags and the separate grade byte to the new native export. Thus it
reuses existing matching, explicit fixture approval and completed policy allow
without duplicating their predicate. Grade input is a synchronous request-scoped
fixture assertion, never stored across requests. A caller must supply the grade
assessment for the exact request it checks; this experiment does not authenticate
that assertion or implement an asynchronous grade-result protocol.

Grade suitability is independent of educational purpose. Educational content can
have unsuitable or unknown grade fit; suitable entertainment still cannot pass
the purpose gate. Neither arts reference annotations nor questionnaire answers
are loaded, treated as product policy, or used as teacher approval. The grade
assertion does not establish the existing explicit fixture approval condition.
All values are synthetic, inert and offline. The optional fixture host is the
only consumer; the default export, web preview and existing host are unchanged.

## Reproduce with existing tools

From the repository root, choose fresh outputs under the authorized parent:

```sh
SCRATCH=/var/folders/7r/z_ly3lz52yb0y4cl3drmxsdr0000gn/T/opencode
src=rattle/reference/stage0/macos
ANTT="$SCRATCH/antt-20261221.aznwb5/antt/target/aarch64-apple-darwin/debug/antt"
/usr/bin/python3 -I -B "$src/test.py" "$ANTT" "$SCRATCH/grade-emit-new" --emit-approval-grade
ASM="$SCRATCH/grade-emit-new/approval_grade/generated.s"
/usr/bin/python3 -I -B "$src/education_grade.py" "$ASM" "$SCRATCH/grade-host-new"
/usr/bin/python3 -I -B "$src/education_approval.py" --native-permit "$ASM" "$SCRATCH/grade-control-new"
/usr/bin/python3 -I -B "$src/test.py" "$ANTT" "$SCRATCH/legacy-emit-new" --emit-approval
/usr/bin/python3 -I -B "$src/education_approval.py" --native-permit "$SCRATCH/legacy-emit-new/approval/generated.s" "$SCRATCH/legacy-control-new"
```

Only existing AnTT `nf` compilation/evaluation and Apple clang/Swift tools are
used. The build runner checks arm64 Mach-O object and executable formats, linked
definitions and direct `bl` calls to all four exports before executing via
`arch -arm64`. The new export uses the normal C header bridge, enabled only with
`NATIVE_GRADE`. No hand-written replacement assembly or mocked gate is used.

## Actual native acceptance and retained evidence

The scratch prefix `grade-a90190` contains the independent source worktree.
Evidence directories under the same parent:

* `grade-a90190-emit2`: successful fresh four-export compilation; assembly SHA-256
  `4e1c6e36b3e7dee2e5aaf9876e4d59bf1c4abb7c69c4da94b13be3b7f781e5bb`.
* `grade-a90190-host-final`: **1311 passing checks**: all 16 boolean quadruples,
  eight three-condition controls, every byte 2–255 in each of the four positions
  with all other flags established (1016 checks), every noncanonical grade byte
  through the Swift overload (254 checks), and 17 host checks for absent/pending,
  educational suggestion without approval, missing/unsuitable/suitable grade,
  legacy permit despite missing grade, revocation, retry/stale request and
  noneducational policy deny despite explicit approval and suitable grade.
  Object SHA-256 `f8d511c8daada9365d4a9eb76fc45f4a3398459a23f2a3f033e21ede40cdee83`;
  host SHA-256 `a23732933eb63e6556acf5ae1c727a8becba61bdf90f8bc749feee7a1f339e99`.
* `grade-a90190-regression`: existing 26 assertions/six snapshots on both Swift
  and native hosts agree exactly using the extended assembly; all existing 771
  native gate checks pass.
* `grade-a90190-legacy-emit` and `grade-a90190-legacy-regression`: ordinary
  `--emit-approval` remains byte-identical to baseline assembly SHA-256
  `5672642fe32209e689936e12de209e2cb4211010206c28b742e3b724b745b518`;
  both hosts again pass 26 checks with identical snapshots, plus 771 gate checks.

Each host directory retains command logs, object/executable formats, symbols,
disassembly, results and `summary.json`. The first emit attempt in
`grade-a90190-emit` failed because the new option initially selected the main
renderer; adding it to the existing export selection fixed this integration
error. Failed evidence was preserved, and fresh directories were used thereafter.

## Limits

Native tests establish this bounded synthetic composition, not the truth of
grade assessments, real teacher identity, production authorization or a formal
proof. Existing host/FFI/source lowering assumptions remain. No proof command,
installation, cryptanalysis, real student/video/device, external API, browser
interaction or playback was involved. No preview listener was touched.
