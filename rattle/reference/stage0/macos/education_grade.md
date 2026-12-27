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
initial consumer; the optional web consumer below explicitly selects this path.
The default export and three-condition preview retain their behavior.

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

## Optional native two-view synthetic playback flow

Follow-up baseline: personal fork `eb542d2afa22f2002346a5bf817c7822fd7c43b2`.
On 2026-12-27 the configured model was `openai/gpt-6.1-sol` and initial measured
`AppleClamshellState` was `No`. An independent temporary worktree at
`$SCRATCH/grade-web-0ef4` was used. The published two-view queue, this document,
and the existing four-export assembly were reviewed before implementation.

`education_web.py build ... --grade-gate` is an explicit opt-in build. It links
the existing `education_grade.swift` overload into the existing serial queue
host with `NATIVE_GRADE` and `GRADE_WEB`. No new Rattle gate or backend is added.
Without the flag, the existing three-condition build and suggested-purpose flow
remain in use. `GRADE_WEB` only suppresses the standalone grade test entry point;
the original `education_grade.py` fixture still runs its 1311 assertions.

In the optional teacher view, two labeled native fieldsets independently record
purpose (`educational`, `noneducational`, `unknown`) and grade suitability
(`suitable`, `unsuitable`, `unknown`). Missing grade remains distinct in status.
The first completed purpose record uses existing replay completion rules;
unknown leaves classification pending. Grade can be revised for its exact queue
request, including withdrawing suitability after approval. A separate explicit
approve/reject fixture event retains the existing first-decision and revocation
rules. Student views display these records without teacher controls.

The selected entry calls `simulatedPermit(for:gradeSuitable:)`; only completed
native purpose allow, matching request, explicit fixture approval and exactly
suitable grade can pass the actual native four-condition export. Every media GET
rechecks this selected entry's native permit before returning the original
silent test clip. Missing/unknown/unsuitable grade, pending purpose, rejection or
revocation stop playback and clear the old media source on the next serial poll.
This is the existing 500 ms polling model, not instantaneous revocation of media
already buffered by a browser. Teacher review selection never changes student
selection; unselected old approvals remain attached to their own rows and cannot
permit the new selected row. Selecting an old still-approved suitable row again
works, as in the existing independent queue. A new process has new IDs and no
restored approvals or grade assertions. No real teacher authentication is added.

### Reproduction and retained native evidence

Use the existing four-export assembly, generated previously from the baseline
source by `--emit-approval-grade`, or generate it as above without a proof option:

```sh
src=rattle/reference/stage0/macos
ASM="$SCRATCH/grade-mir-83e9-emit/approval_grade/generated.s"
/usr/bin/python3 -I -B "$src/education_web.py" build "$ASM" "$SCRATCH/grade-web-new" --grade-gate
/usr/bin/xcrun swiftc -parse-as-library -module-cache-path "$SCRATCH/grade-web-new/video-cache" "$src/education_synthetic_video.swift" -o "$SCRATCH/grade-web-new/synthetic-video"
"$SCRATCH/grade-web-new/synthetic-video" "$SCRATCH/grade-web-new/silent.mp4"
/usr/bin/python3 -I -B "$src/education_grade_web_test.py" "$SCRATCH/grade-web-new/education-swift" "$SCRATCH/grade-web-new/silent.mp4"
/usr/bin/python3 -I -B "$src/education_web.py" serve "$SCRATCH/grade-web-new/education-swift" --port 8771 --synthetic-media "$SCRATCH/grade-web-new/silent.mp4"
```

Use a fresh module cache and a single canonical path spelling on macOS. An
initial generator compile reused the web cache through `/var` while cached
imports named `/private/var`; Swift diagnosed duplicate modules and crashed.
A separate canonical `/private/var/.../video-cache` resolved this local cache
issue. The unchanged generator then verified one video track, zero audio tracks,
288 frames at 24 fps, and 12 seconds. Its original moving geometric pattern is
the only media used. No installation or imported video was needed.

`grade-web-0ef4-final` retains the assembled ARM64 object, linked Swift host,
formats, symbols, disassembly and `summary.json`. The build verified actual
direct `bl` calls to `education`, `replay_matches`, `approval_permit` and
`approval_grade_permit`, then executed the host with `arch -arm64`.
Assembly hash remains `4e1c6e36b3e7dee2e5aaf9876e4d59bf1c4abb7c69c4da94b13be3b7f781e5bb`;
optional web host SHA-256 is
`73b831b5c0f748a5594a11eefef001c5f66b4b3e4447e6c04698dc06edd1d304`.

Actual checks passed:

* `education_grade_web_test.py`: **43 checks** over real HTTP, serial Swift and
  native gates, including media denied for missing/unknown/unsuitable grade,
  suitable-without-purpose, noneducational purpose despite suitable approval,
  successful exact media response, selection, first completed purpose/approval,
  revocation and stale/previous-run request events; ephemeral listener released.
* The ordinary build in `grade-web-0ef4-legacy` passed the unchanged
  `education_web_test.py` **67 checks**, including its media and queue paths;
  its ephemeral listener was released. `grade-web-0ef4-gate-regression` passed
  the existing standalone **1311** native grade checks.
* Orca browser automation used a new isolated profile and two new tabs on
  `127.0.0.1:8771`, leaving all original 8765–8770 tabs and servers untouched.
  **17 focused browser checkpoints** passed with actual buttons/selections,
  accessibility snapshots and media state: unknown/unsuitable/missing blocked,
  suitable alone blocked, suitable plus educational approval loaded the exact
  request media with advancing `currentTime`, changing to unknown cleared the
  source, new selections did not inherit old approval, old conflicting decisions
  were rejected, and revocation cleared playback. The suitability button also
  worked through keyboard focus plus Enter. Teacher controls were absent from
  the student view at every checkpoint. Final-source checks were repeated after
  restarting only the new server. Browser script and raw command/state evidence
  are `$SCRATCH/grade-web-0ef4-browser-check.py` and
  `$SCRATCH/grade-web-0ef4-browser-results.json`.

### Managed preview and scope

The retained Orca-managed terminal is
`term_d139874a-45a3-4c8d-a8a6-410f40deef58`, titled
`Optional grade gate · 127.0.0.1:8771`. Open
`http://127.0.0.1:8771/#student` or `http://127.0.0.1:8771/#teacher`.
Stop only this preview with Ctrl-C in that terminal, or:

```sh
orca terminal send --terminal term_d139874a-45a3-4c8d-a8a6-410f40deef58 --interrupt
```

The server shuts down its child Swift host and releases the listener. The
original 8765–8770 previews and their states were not changed. This follow-up
used existing tools, synthetic fixture records and an original silent clip only:
no extra proof, external API, real account/student/device/video, installation,
cryptanalysis or vulnerability reproduction was involved. Reference annotations
and questionnaire answers remain separate; neither becomes policy or approval.
