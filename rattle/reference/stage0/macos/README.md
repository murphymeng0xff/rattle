# Native u8 returns, calls and array indexing on macOS arm64

This regression runs a call, array projections and constant returns (0, 37 and 42)
through selected stage0 definitions and a community Apple renderer:

```rattle
fn identity(x: u8) -> u8 { x }
fn main() -> u8 { identity(37) }
```

```rattle
fn main() -> u8 { let a: [u8; 3] = [10, 20, 37]; a[2] }
```

The driver applies `storage.patch` to the exported Apple backend and passes the
original MIR definitions to it unchanged. This tests the handoff
between these two snapshots, not the current checkout's compiler or `stage0.sh`.
It does not bootstrap Rattle or check a generated correctness proof.

## Run from the repository root

Use an Apple Silicon MacBook with its lid open, Apple command line tools (including
Git with `--no-lazy-fetch`), Python 3.9+ and a locally built native `antt` from the
baseline. Both commits and the blobs used by `git archive` must already be in this
repository's object store. The second commit may be absent from a normal clone.
The test does not fetch objects or invoke build scripts from either snapshot.

The output directory must be outside **every Git checkout**, including linked
worktrees and paths reached through symlinks. The driver rejects such paths before
creating output: even `git apply --no-index` can exit successfully while silently
skipping `storage.patch` when extraction is inside a checkout. Approval emission
continues to use its intentionally unpatched backend in external scratch.
The focused regression needs no AnTT execution:

```sh
python3 -IB rattle/reference/stage0/macos/output_path_test.py "$SCRATCH/output-path-test"
```

Use a new external scratch directory; this regression creates its own tiny Git
fixture solely to reproduce the silent skip and check early rejection.

### Obtaining the pinned source objects

At documentation baseline `b2733be3e3ece48569f2e8903a9508a8c71c5d4d`,
`test.py` pins these two independent snapshots:

| Snapshot | Commit | Used by |
| --- | --- | --- |
| `BASE` | `3237c1496bb7566637d2bacf51c67d8c984d4e56` | Default regression frontend |
| `APPLE` | `ddc716f99270bf677b37b4ac7c32371ebed834c1` | Every mode's Apple backend, including `--emit-education` |

GitHub metadata checked on 2026-12-26 shows the personal fork
`murphymeng0xff/rattle` advertising only `main` (at `BASE`) and
`rattle-stage0-macos` (24 commits ahead of `BASE`). PR #3's head is `APPLE`,
on `eugenebokhan/rattle:apple-arm64`, and is advertised by the upstream
`anthropics/rattle` as `refs/pull/3/head`. `APPLE` is not an ancestor of either
fork branch. An ordinary unfiltered fork clone therefore includes `BASE` but
does not bring in the PR snapshot through its branch history. GitHub being
able to display a commit in the fork network does not make it a local object.

In an existing fork clone, the missing snapshot can be obtained with one
explicit, pinned shallow fetch from the upstream repository:

```sh
git fetch --depth=1 --no-tags https://github.com/anthropics/rattle.git \
  ddc716f99270bf677b37b4ac7c32371ebed834c1
```

This retrieves the snapshot without its parent history and does not change the
checked-out branch. If a shallow clone also lacks `BASE`, fetch just that
snapshot from the personal fork:

```sh
git fetch --depth=1 --no-tags https://github.com/murphymeng0xff/rattle.git \
  3237c1496bb7566637d2bacf51c67d8c984d4e56
```

Commit existence alone is insufficient for a partial (`--filter=blob:none`)
clone: the selected trees and blobs must also be local. These offline archive
checks are a stronger, whole-snapshot check and execute no snapshot code:

```sh
git --no-lazy-fetch --no-replace-objects archive --output=/dev/null \
  3237c1496bb7566637d2bacf51c67d8c984d4e56
git --no-lazy-fetch --no-replace-objects archive --output=/dev/null \
  ddc716f99270bf677b37b4ac7c32371ebed834c1
```

An independent, unfiltered `--depth=25 --single-branch --no-checkout` clone of
the fork's `rattle-stage0-macos` at the documentation baseline contained `BASE`
and lacked `APPLE`. After the single upstream fetch above, both whole-snapshot
archive checks and the generator's exact selected-path archives succeeded with
lazy fetching disabled. No full history was downloaded. This verifies source
object availability only; a locally built compatible `ANTT`, Apple tools and
the retained validated assembly required by the Swift examples are separate
prerequisites. Generation, execution and proof checking were not rerun here.

```sh
work=$(mktemp -d)
/usr/bin/python3 -I rattle/reference/stage0/macos/test.py "$ANTT" "$work/results"
```

Set `ANTT` to the executable path. The output directory must be new. A successful
test exits 0 and prints `array-sixteen run 61`, `array-thirty-two run 93`,
`array-sixteen-oob rejected`, `array-thirty-two-oob rejected`,
`array-one run 13`, `array-two run 22`, `array-four run 42`,
`array-five run 5`, `array-six run 6`, `array-seven run 7`, `array-eight run 8`,
`array run 37`, `array-middle run 20`, `array-one-oob rejected`, `array-two-oob rejected`,
`array-oob rejected`, `array-four-oob rejected`, `array-five-oob rejected`,
`array-six-oob rejected`, `array-seven-oob rejected`, `array-eight-oob rejected`,
`call run 37`, `0 run 0`, `37 run 37`, `42 run 42`, `escape rejected`
and `overwrite rejected`. Only positive cases produce `generated.s`, `main` and
`entry.hex`. Each case keeps `main.rt`, the two source trees, generated modules and per-step
`.out` (stdout), `.log` (directory, command, timeout, stderr, sampled RSS and
elapsed time) and `.exit` files. Keep this directory local: logs contain paths.
AnTT runs one job at a time with 4 GiB limits and 180 seconds per evaluation.
The driver stops if the lid state is closed or unknown.

### Independent pinned Apple multicall rebuild

This separate example uses upstream [PR #3](https://github.com/anthropics/rattle/pull/3)
at source commit `53d89015f567d8f652be34c47e122b1d49bf63b3`, whose PR head
was checked on 2027-01-01. The documentation fork baseline is
`e5f3013c8b4fc8b47d6dcd88887a9fa4e3cbfffa`. This source pin is independent
of the older `BASE`/`APPLE` snapshots used by `test.py` above.

**Prepare sources before the offline phase.** Obtain the required source files
from that exact upstream commit, retaining directory layout, raw symlink targets
and project descriptors. Git object acquisition, any lazy blob fetching, source
extraction and sample extraction belong to preparation, not to an offline
rebuild. Do not assume an ordinary fork clone contains this PR commit. The
conservative input set used for the recorded rebuilds comprised `.antt` files,
`antt-project.json` descriptors, symbolic links, and
`rattle/bootstrap/apple/{build.sh,core.rt}`, plus the generated sample below.
All link targets must resolve within the prepared source layout. Do not copy
old executables, build directories, intermediate artifacts or build caches.

`multicall.rt` is a **generated example**, not an original upstream path:
extract only the body of the `cat > "$work/multicall.rt" <<'PROGRAM'`
heredoc in the pinned
[`check.sh`](https://github.com/anthropics/rattle/blob/53d89015f567d8f652be34c47e122b1d49bf63b3/rattle/bootstrap/apple/check.sh).
Do not run `check.sh` to obtain it: that script runs a much larger suite,
including simulator cases. Place the extracted body at the prepared root as
`multicall.rt`.

The retained input audit covered all 1,201 selected entries in each successful
build: 1,200 non-generated entries had content blobs matching the pinned
upstream paths. Of these, 1,199 also matched Git modes; `build.sh` alone had
mode `100644` in the retained copies versus upstream `100755`, with identical
content blob `8454582a580cb2d9610932d4197400e931920207`. Invoking it through
`/bin/bash` avoids requiring that execute bit. All 210 symlinks matched both
their raw target bytes and mode `120000`. The remaining entry, `multicall.rt`,
was checked against the pinned heredoc. This covers the selected input set,
not the entire repository or a proven minimal dependency closure.

**Offline rebuild prerequisites:** native arm64 macOS, existing Apple command
line tools (`xcrun`, the macOS SDK and clang), an existing compatible native
arm64 AnTT executable, the prepared inputs, and a new empty scratch directory
outside every Git checkout. Set `ANTT` explicitly to that executable's absolute
path and `PREPARED_INPUTS` to the prepared input root. Check the executable
with `/usr/bin/file "$ANTT"`; it must be a native arm64 Mach-O executable.
The AnTT binary is external to the 1,201-entry input audit: its build-source
provenance was not verified.

For each attempt, enter a separate new empty scratch directory, then copy only
the prepared inputs with symlinks preserved. The following commands assume
`ANTT` and `PREPARED_INPUTS` have already been set; they perform no download.
The network-denial policy applies to both compilation and execution:

```sh
: "${ANTT:?Set ANTT to the absolute path of the existing arm64 AnTT executable}"
: "${PREPARED_INPUTS:?Set PREPARED_INPUTS to the pinned prepared source root}"
cp -a "$PREPARED_INPUTS/." .
export ANTT
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
export HOME="$PWD" TMPDIR="$PWD" CLANG_MODULE_CACHE_PATH="$PWD/cache"
export RAYON_NUM_THREADS=1 GIT_ALLOW_PROTOCOL=none GIT_NO_LAZY_FETCH=1
/usr/bin/file "$ANTT"
ANTT="$ANTT" /usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)' \
  /bin/bash rattle/bootstrap/apple/build.sh macos multicall.rt macos-multicall
build_status=$?
test "$build_status" -eq 0 || exit "$build_status"
/usr/bin/file macos-multicall
/usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)' \
  ./macos-multicall > stdout.bin
run_status=$?
/usr/bin/od -An -v -tx1 stdout.bin
test "$run_status" -eq 0 || exit "$run_status"
printf 'ABCD\n' | /usr/bin/cmp - stdout.bin
```

The pinned `build.sh` invokes AnTT with `--no-cache`, renders and links the
program, and checks the resulting Mach-O bytes against the lowered MIR before
returning success. Two recorded successful rebuilds started from separate empty
directories populated only with these inputs, with network access denied by
the system sandbox and writes confined to each build directory (plus
`/dev/null`). A numeric loopback connection probe under the same network-denial
policy failed with `EPERM`; no service was started. Both builds exited **0**;
both outputs were **Mach-O 64-bit executable arm64**; both executions exited
**0** and produced exactly **`41 42 43 44 0a`** (`ABCD` plus newline).
An interrupted second attempt was retained separately and is not counted as a
successful rebuild. These are behavioral rebuild results, not a claim of
bit-identical executable files. The `ABC`/exit-66 example elsewhere in this
document is a different sample.

### Start the synthetic grade demo

From the checkout root on arm64 macOS, set `ANTT` to an existing local AnTT
executable and `SCRATCH` to an existing writable directory outside the checkout.
Choose a **new** output name each time:

```sh
/usr/bin/python3 -I -B rattle/reference/stage0/macos/education_web.py start-grade "$ANTT" "$SCRATCH/grade-demo-1"
```

This runs the offline preflight below, then executes AnTT to emit the four-condition
assembly, links and checks the Swift web host, and creates a silent synthetic clip.
Open the printed `http://127.0.0.1:<port>` with `/#student` and `/#teacher` in two
tabs. Submit the algebra sample, record educational purpose and suitable grade,
then approve. Ctrl-C stops the server and host. The output retains `preflight.json`,
`emit/` and `web/` (including build logs and `summary.json`) for inspection.

Optionally append `--macos-deployment-target 13.0` to `start-grade` or
`education_web.py build`. Use `MAJOR.MINOR` (11.0 or later) supported by the
installed toolchain and the APIs in use. The example passes `-target
arm64-apple-macosx13.0` to clang for `education.o` and swiftc for the web host
and, with `start-grade`, the synthetic video generator. Omit the option to keep
the compiler defaults. Inspect `minos` with `xcrun vtool -show-build` on each
output. A deployment marker does not establish runtime compatibility on that OS.

### Explicit offline preflight

From the repository root, with an **existing** native AnTT executable and a
new build-output path under an authorized scratch parent:

```sh
/usr/bin/python3 -I -B rattle/reference/stage0/macos/preflight.py \
  "$ANTT" "$SCRATCH/new-stage0-results"
```

This optional command prints JSON to stdout and exits 0 when the checked
prerequisites pass, or 1 with named `failures`. It creates no output directory,
cache, ledger or report file. Redirect stdout only to an authorized local path
if evidence is wanted; reports include machine-local paths. `verified` and
`unverified` are separate, and `ready_for_attempt` means only that the listed
checks passed, not that compilation or a proof succeeded.

The check reuses `test.py`'s `BASE`, `APPLE`, repository root, `check_lid` and
assertions, plus the existing Swift driver's SHA-256 helper. It recognizes a
Git worktree through `git rev-parse`, including a `.git` **file**. Both complete
snapshots are archived to `/dev/null` with `--no-lazy-fetch` and
`--no-replace-objects` (also set in Git's environment); nothing is fetched or
extracted. This is stronger than checking commit existence in a partial clone.

It checks the explicit AnTT path's existence, executable permission, native
arm64 Mach-O format and hash **without executing AnTT**. It checks Python 3.9+,
the native arm64 host, and installed Apple clang/Swift versions directly in
the selected developer directory. Required system tool paths are checked
without invoking compiler wrappers or `xcrun`. No rustup, Cargo, Bazel,
package manager, community script, install or build command is invoked.

The declared local-input scope is the default Stage 0 generator and the
`education_swift.py` bridge: `test.py`, `storage.patch`, `education_swift.py`,
`education_swift.swift` and `education.h`. Missing files, dangling symlinks and
carriage returns are checked only in these required text inputs; binary/tool
paths are also checked for missing or dangling inputs. The line-ending check
reads **all bytes of these five files**, not a repository-wide scan or an
assertion about every `.antt` file. Snapshot archives preserve symlinks without
resolving their targets; AnTT mount resolution remains unverified.

The requested output must not exist (including a dangling symlink), its parent
must already exist with write/search permissions, and it must be outside the
checkout. No write probe is made, so successful future creation, disk capacity
and races remain unverified. AnTT source provenance and CLI compatibility,
retained assembly validity, compilation, linking, execution and proof results
are also explicitly unverified. Other build modes may need additional inputs.

Focused acceptance uses a real `.git`-file worktree and a fresh evidence path:

```sh
/usr/bin/python3 -I -B rattle/reference/stage0/macos/preflight_test.py \
  "$ANTT" "$SCRATCH/new-preflight-evidence"
```

The acceptance driver alone creates its evidence directory and fixtures. It
runs four actual subprocess cases: normal prerequisites, missing AnTT, dangling
AnTT link and occupied output. It requires explicit failure diagnostics,
preserves an occupied-output sentinel, and verifies that preflight never
creates the proposed build directory. No AnTT program or compiler build runs.

Actual acceptance on 2026-12-27 used an independent authorized scratch worktree
at baseline `87f7383957664a65ee37aa2c44b631a7a4a5d300`, configured model
`openai/gpt-6.1-sol`, and measured `AppleClamshellState = No`. All four cases
passed with the existing arm64 AnTT (SHA-256
`b7a73b94d5dd96b2aef021092d3eb9855abfb1c9b5c7dd6464d2ac56ea910be6`),
Apple clang 21.0.0, Swift 6.4, Apple Git 2.54.0 and Python 3.9.6. Both complete
offline archives passed. Build output stayed absent and the occupied-output
fixture stayed unchanged. Machine-local JSON, stderr and exit-status evidence
remain in authorized scratch, with no generated evidence committed.

## Check local Pair fields

With `ANTT` set as above, run this standalone check:

```sh
work=$(mktemp -d)
/usr/bin/python3 -I rattle/reference/stage0/macos/test.py --check-pair "$ANTT" "$work/results"
```

`pair_first` and `pair_second` each take two `u64` arguments, construct a local
`Pair` with two `u64` fields and return one field. `pair.c` checks both results
against a C struct for all ordered pairs of six values. The native run passed:
`pair pairs=36 calls=72 mismatches=0`. Only scalars cross the C boundary.

Separate probes tested the same `Pair` by value. For exported functions,
`check_export` in `Crates.antt` rejected both a `Pair` parameter and a `Pair`
return type before machine code generation.

In one probe an internal helper took a `Pair` by value; in another it returned
one by value. Each case passed all 72 native comparisons. Both calls appeared
as `Syntax.call` in MIR, but the Apple scalar generator inlined them before
clang ran.
These checks do not verify aggregate passing across a native call, the C ABI
for aggregates, or physical layout.

## Check local Mixed fields

With `ANTT` set as above:

```sh
work=$(mktemp -d)
/usr/bin/python3 -I rattle/reference/stage0/macos/test.py --check-mixed "$ANTT" "$work/results"
```

`mixed_byte`, `mixed_word` and `mixed_wide` each construct a local `Mixed` and
return its `u8`, `u32` or `u64` field, respectively. `mixed.c` compares the
results with an independent C struct for all 256 byte values combined with
12 words and 13 wide values. Expect
`mixed triples=39936 calls=119808 mismatches(u8,u32,u64)=0,0,0`.
Only scalars cross the C boundary. This checks field reads only, not the C ABI
for aggregates or physical layout.

## Check local nested fields

```sh
work=$(mktemp -d)
/usr/bin/python3 -I rattle/reference/stage0/macos/test.py --check-nested "$ANTT" "$work/results"
/usr/bin/python3 -I rattle/reference/stage0/macos/test.py --check-nested-chain "$ANTT" "$work/chain"
```

The first command uses the unpatched Apple backend (`ddc716f9`). In `nested.rt`,
`nested_byte` returns `m.a` directly. `nested_word` and `nested_wide` bind
`let inner = m.inner;` and then return `inner.b` or `inner.c`.

The second command uses `nested_chain.rt` and applies `storage.patch` to the
exported backend. The chained reads `m.inner.b` and `m.inner.c` lower to a load
through two projections on one local `with_storage` slot. The patch checks the
single-variant types `Outer { u8, Inner }` and `Inner { u32, u64 }`, matches the
constructor copies and one initializing store, then forwards the selected scalar
register. `NestedChainMir.antt.in` checks a valid word read and rejects missing
initialization, wrong slots, types, variants or indices, a bare field write, a loop
and use of the pointer after the slot ends.

For each command, `nested.c` compares all three results with an independent C
struct for every combination of 6 bytes, 6 words and 7 wide values. Expect
`nested triples=252 calls=756 mismatches(u8,u32,u64)=0,0,0`.
Only scalar arguments and results cross the C boundary. This checks field
values, not physical layout or the aggregate ABI.

## Check one local nested update

```sh
work=$(mktemp -d)
/usr/bin/python3 -I rattle/reference/stage0/macos/test.py --check-nested-write "$ANTT" "$work/results"
```

After the same initialization, `nested_write.rt` assigns `m.inner.b = next;`
once and returns either `m.inner.b` (now `next`) or `m.inner.c` (still `z`).
The patched Apple backend accepts three fresh `u32` copies, the same-slot
store to `inner.b`, a unit constant and its copy, then one chained load.
`NestedWriteMir.antt.in` checks this sequence and rejects wrong slots, types,
variants, fields, broken copies, reused temporaries, bare and repeated writes.
Only scalars cross the ABI. `nested_write.c` independently updates a C struct
over 3 bytes, 6 original words, 5 wide values and 6 replacement words. Expect
`nested_write cases=540 changed=450 calls=1080 mismatches(u32,u64)=0,0`.

## Check two ordered local nested updates

```sh
work=$(mktemp -d)
/usr/bin/python3 -I rattle/reference/stage0/macos/test.py --check-nested-two "$ANTT" "$work/results"
```

`nested_two.rt` initializes the same single-variant `Outer` and `Inner`,
writes `m.inner.b = word;` then `m.inner.c = wide;` in one private slot,
and returns one updated field per export. Only scalars cross the ABI.
`storage.patch` checks both three-copy chains, stores and unit results,
then checks that the construction, both updates and final load use distinct
fresh temporaries. `NestedTwoMir.antt.in` exercises the valid sequence and
rejects wrong roots, projections, types, broken copies, reused locals,
repeated stores, a lone wide store and reversed order.

`nested_two.c` updates an independent C struct for three bytes and all
combinations of five old and new values at each width. Expect
`nested_two cases=1875 both_changed=1200 calls=3750 mismatches(u32,u64)=0,0`.

## Check one conditional nested update

```sh
work=$(mktemp -d)
/usr/bin/python3 -I rattle/reference/stage0/macos/test.py --check-nested-conditional "$ANTT" "$work/results"
```

`nested_conditional.rt` uses the same local `Outer` and `Inner` and writes
`if flag == 1 { m.inner.b = next; }`. The word export returns `next` on a
hit and the original `y` otherwise. The wide export always returns `z`.
Only scalars cross the ABI. `NestedConditionalMir.antt.in` checks the lowered
shape and rejects wrong types, reused temporaries, broken copies, a different
comparison constant, wrong slots or projections, repeated writes, incorrect
exit depths and a broken unit join.

`nested_conditional.c` updates an independent C struct for all 256 flag bytes
(including 0, 1, 2 and 255), six distinct old/new word pairs and two wide
values including `0xfedcba9876543210`. Expect
`nested_conditional taken=12 skipped=3060 calls=6144 mismatches(u32,u64)=0,0`.

## Batch the four patched nested checks

```sh
work=$(mktemp -d)
driver=rattle/reference/stage0/macos/test.py
/usr/bin/time -p /usr/bin/python3 -I "$driver" --check-nested-batch "$ANTT" "$work/batched"
```

Expect `PASS 4 nested checks: calls=11730 mismatches=0`. One patched Apple
export (`ddc716f9`) serves two single-job `antt nf` calls. `Lower` evaluates
four independent sources in order: chain, write, conditional, two. `Probe`
evaluates each normalized MIR in its own `Nested*Mir.antt.in` module. The
driver splits both tuples structurally, then links and runs four separate
C comparisons (756, 1080, 6144 and 3750 calls). Chain uses `nested.c`.
The unpatched `--check-nested` is separate.

`batched/batch/` holds the shared stage outputs, stderr logs, exit codes and
`rerun.txt` with individual commands. A failed stage or malformed tuple stops
the batch before linking. A refused input (represented by a `none` placeholder
in Probe), failed MIR probe or failed C comparison reports the case and lets
the other checks finish. Any failure exits nonzero. Interruptions and limits
stop the run without retries; SIGTERM exits 143.

For a serial comparison, use the same `work`, `driver` and `ANTT`:

```sh
time (
  set -e
  for case in chain write conditional two; do
    /usr/bin/python3 -I "$driver" "--check-nested-$case" "$ANTT" "$work/$case"
  done
)
(
  set -e
  for case in chain write conditional two; do
    case "$case" in
      chain) summary=triples.out ;;
      conditional) summary=conditional.out ;;
      *) summary=writes.out ;;
    esac
    for file in main.rt Lower.out Probe.out generated.s "$summary"; do
      cmp "$work/$case/nested_$case/$file" "$work/batched/nested_$case/$file"
    done
  done
)
```

On one Apple Silicon Mac with debug AnTT and no cache, a fresh serial run
took 73.56 s and a batch took 20.23 s. All four inputs, both stage results
per case, assembly files and C summaries matched byte for byte.

## Check one local Mixed update

```sh
work=$(mktemp -d)
/usr/bin/python3 -I rattle/reference/stage0/macos/test.py --check-mixed-write "$ANTT" "$work/results"
```

This applies `storage.patch` to the pinned Apple backend. Each export initializes
a private `Mixed`, replaces one field and returns one field. For each write the
C caller checks the updated value and both untouched fields in separate calls.
The middle-word check varies the old and new words independently over five
values each, with all 256 bytes and six wide values.

For first- and last-field writes, C updates its own local struct over six bytes,
five words and eight wide values, including both sides of the 32-bit boundary.
The replacement ranges independently over the corresponding set. `changed`
counts cases where the replacement differs from the original field. Expect:

```text
mixed_write cases=38400 calls=115200 mismatches(u8,u32,u64)=0,0,0
mixed_write u8 cases=1440 changed=1200 calls=4320 mismatches(u8,u32,u64)=0,0,0
mixed_write u64 cases=1920 changed=1680 calls=5760 mismatches(u8,u32,u64)=0,0,0
```

The patch tracks register values for a non-generic named type with one
`(u8, u32, u64)` variant. It forwards one field store to one final load,
keeping the other fields intact. `MixedWriteMir.antt.in` checks a shortened
positive control and rejects missing initialization, wrong slots, types,
variants or indices, repeated field writes, loops, a live pointer and multiple
live locals before rendering the original exports. Only scalar arguments and
results cross the boundary. This tests neither physical layout nor an aggregate
C ABI, and does not check the generated proof.

## Check two distinct local Mixed updates

```sh
work=$(mktemp -d)
/usr/bin/python3 -I rattle/reference/stage0/macos/test.py --check-mixed-two "$ANTT" "$work/results"
```

`storage.patch` recognizes two straight-line stores to distinct fields of one
initialized private `Mixed`, with the three copies of the second input and the
unit temporaries emitted by lowering. A single final load selects either new
register or the original untouched field. Only that scalar may be live on exit.
`MixedTwoMir.antt.in` checks a positive control and rejects repeated writes to
the same field, a third store, broken copies, wrong types, slots, variants or
indices, missing initialization, loops, pointer escape and extra live locals.

The three exports write `b: u32` then `c: u64` and separately return `b`, `c`
and the unchanged `a: u8`. `mixed_two.c` compares them with C struct assignments
for every byte and five independent choices for each old and new word and wide
value. Only scalars cross the ABI. Expected output:

```text
mixed_two cases=160000 both_changed=102400 calls=480000 mismatches(u8,u32,u64)=0,0,0
```

## Check a conditional local Mixed update

```sh
work=$(mktemp -d)
/usr/bin/python3 -I rattle/reference/stage0/macos/test.py --check-mixed-conditional "$ANTT" "$work/results"
```

The pinned Apple backend with `storage.patch` recognizes the nested blocks for
`if flag == 1 { m.b = next; }` followed by one scalar field load. Only the
`u32` result needs a branch: it selects the replacement on equality and the
original register otherwise. The `u8` and `u64` loads keep their original values.
`MixedConditionalMir.antt.in` checks a positive control and malformed MIR before
rendering the three exports. The slot must be initialized, outside a loop, and
dead on exit with only the loaded scalar live. No aggregate crosses the C ABI.

The C reference checks every byte flag against a cross product of boundary
values, including equal and distinct old and new words. Expected output:

```text
mixed_conditional taken=1080 skipped=275400 calls=829440 mismatches(u8,u32,u64)=0,0,0
```

## Run all eight integer checks

With `ANTT` set as above, use a fresh output directory:

```sh
work=$(mktemp -d)
/usr/bin/python3 -I rattle/reference/stage0/macos/test.py --check-integers "$ANTT" "$work/results"
```

This runs `--check-i64-lt`, `--check-u64-lt`, `--check-widen`, `--check-narrow`,
`--check-zero-extend`, `--check-i64-shr`, `--check-u64-shr` and
`--check-u64-shr-range` in order. Each check keeps its own subdirectory with
`.out`, `.log` and `.exit` files. The driver stops at the first failure and
reports the case and log location, or prints
`PASS 8 integer checks: calls=2344 mismatches=0`.

### Generate the nine exports once

```sh
/usr/bin/python3 -I -B rattle/reference/stage0/macos/test.py \
  --check-integers-batch "$ANTT" "$work/batched"
```

This option joins the same eight sources in `batch/main.rt`, runs one AnTT
evaluation and assembles `batch/generated.s` once. Before linking, `nm -gUj`
must report exactly `_i64_lt`, `_u64_lt`, `_widen`, `_checked_narrow`,
`_zero_extend`, `_i64_shr`, `_u64_shr`, `_u64_shr_valid` and `_checked_u64_shr`
in `batch/generated.o`. Each C host links that object
separately and runs in its own case directory. The success summary is the same.

`FAIL batch generation` covers source preparation through symbol validation;
inspect `batch/` for the step logs and outputs. `FAIL C check <case>` identifies
the first failed link or comparison; inspect `<case>/` and the reported pass
count. Use the individual commands below to isolate a source if generation fails.

For the original five checks on 2026-12-28 with native arm64 debug AnTT and Apple clang 21.0.0, one fresh
batch run took 10.62 s and one fresh serial run took 45.58 s. Both matched all
244 calls. These are `/usr/bin/time -p` real times for the complete Python
commands, including snapshot extraction, generation, linking and execution.

## Signed i64 arithmetic right shift

```sh
work=$(mktemp -d)
/usr/bin/python3 -I rattle/reference/stage0/macos/test.py --check-i64-shr "$ANTT" "$work/results"
```

The driver checks for a 64-bit register `asr` in the linked `_i64_shr` function
(`i64_shr/code.out`). The C host compares 15 signed values, including both
extremes, at every shift count from 0 through 63 against `floor(x / 2^n)`
using unsigned division instead of C signed right shift. Expect
`i64_shr calls=960 mismatches=0`.

## Unsigned u64 logical right shift

```sh
work=$(mktemp -d)
/usr/bin/python3 -I rattle/reference/stage0/macos/test.py --check-u64-shr "$ANTT" "$work/results"
```

The driver checks for a 64-bit register `lsr` in the linked `_u64_shr` function
(`u64_shr/code.out`). The C host compares 15 unsigned values, including high-bit
and alternating-bit patterns, at every shift count from 0 through 63 against
unsigned division by `2^n`. Expect `u64_shr calls=960 mismatches=0`.

## Checked u64 shift counts

```sh
work=$(mktemp -d)
/usr/bin/python3 -I rattle/reference/stage0/macos/test.py --check-u64-shr-range "$ANTT" "$work/results"
```

For each of the same 15 values, the C host calls `u64_shr_valid(n)` and
`checked_u64_shr(x, n)` at 0, 1, 63, 64, 65 and `UINT32_MAX`. Below 64 it
expects status 1 and the unsigned quotient `x / 2^n`. Otherwise it expects
status 0 and value 0, without forming the divisor. The separate status
distinguishes rejection from a valid zero result. The driver checks the linked
`_checked_u64_shr` in `checked_u64_shr/code.out`: the unsigned `b.lo` branches
to the shift path and the out-of-range path returns zero before `lsr`.
Expect `checked_u64_shr calls=180 mismatches=0`.

## Signed i64 less-than

From the repository root with `ANTT` set as above:

```sh
work=$(mktemp -d)
/usr/bin/python3 -I rattle/reference/stage0/macos/test.py --check-i64-lt "$ANTT" "$work/results"
```

The unpatched `APPLE` snapshot lowers and renders `i64_lt.rt`, which returns
`(a < b) as i32` for two `i64` arguments. Apple clang links the generated
assembly with `i64_lt.c`. The arm64 executable compares each result with C's
signed `<` for all ordered pairs, including equality, drawn from the two
`int64_t` limits and their immediate neighbors, both `int32_t` limits,
`-2^32`, zero and `2^32`. The last three share their low 32 bits, so a
truncated comparison fails. Success prints `i64_lt pairs=81 mismatches=0`.

## Unsigned u64 less-than

From the repository root with `ANTT` set as above:

```sh
work=$(mktemp -d)
/usr/bin/python3 -I rattle/reference/stage0/macos/test.py --check-u64-lt "$ANTT" "$work/results"
/usr/bin/otool -tvV "$work/results/u64_lt/compare" | grep -A7 '^_u64_lt:'
```

`u64_lt.c` checks `(a < b) as i32` against C's `uint64_t` comparison for all
121 ordered pairs of 11 values, including equality, zero, `UINT64_MAX` and
both sides of `2^63`. Some pairs differ only in their high or low 32 bits.
Success prints `u64_lt pairs=121 mismatches=0`. Look for `cmp x0, x1`
followed by the unsigned branch `b.lo` in `_u64_lt`.

## Signed i32 to i64 widening

From the repository root with `ANTT` set as above:

```sh
work=$(mktemp -d)
/usr/bin/python3 -I rattle/reference/stage0/macos/test.py --check-widen "$ANTT" "$work/results"
/usr/bin/otool -tvV "$work/results/widen/compare" | grep -A3 '^_widen:'
```

The unpatched `APPLE` snapshot renders `widen.rt` (`x as i64`). Apple clang
links it with `widen.c`, which compares the full result with `(int64_t)x` for
both `int32_t` limits, their immediate neighbors, `-123456789`, `-1`, zero,
`1` and `123456789`. Success prints `widen values=9 mismatches=0`. In the
linked `_widen`, `sxtw x1, w0` sign-extends the argument before `mov x0, x1`
and `ret` return the 64-bit value.

## Unsigned u32 to u64 widening

From the repository root with `ANTT` set as above:

```sh
work=$(mktemp -d)
/usr/bin/python3 -I rattle/reference/stage0/macos/test.py --check-zero-extend "$ANTT" "$work/results"
/usr/bin/otool -tvV "$work/results/zero_extend/compare" | grep -A3 -E '^_(with_high_bits|zero_extend):'
```

`zero_extend.c` checks the full result of `zero_extend.rt` against `(uint64_t)x`
for 11 inputs including zero, both sides of the bit 31 transition and `UINT32_MAX`.
An ordinary C call can leave the upper half of `x0` clear, masking a missing
zero extension. The second call uses `orr` to set those bits to ones and `b`
to tail-call the same export. In `_zero_extend`, `mov w1, w0` clears the upper
half of `x1` before `mov x0, x1`. Success prints `zero_extend calls=22 mismatches=0`.

## Checked signed narrowing

From the repository root with `ANTT` set as above:

```sh
work=$(mktemp -d)
/usr/bin/python3 -I rattle/reference/stage0/macos/test.py --check-narrow "$ANTT" "$work/results"
/usr/bin/otool -tvV "$work/results/checked_narrow/compare" | grep -A21 '^_checked_narrow:'
```

`checked_narrow.rt` converts an `i64` to `i32` and back only when it fits.
Otherwise it returns the distinct `i64` marker `2147483648`. The C reference
expects the original input or `INT32_MAX + 1` computed in 64 bits. It checks
both `i64` extremes, both `i32` limits and their immediate neighbors, and
`-1`, `0` and `1` (seven accepted, four rejected). Success prints
`checked_narrow values=11 mismatches=0`.

In the linked `_checked_narrow`, check that both signed `b.lt` branches jump
past `mov w1, w0; sxtw x0, w1; ret` to blocks returning `0x80000000` in `x0`.
This is a functional regression for the pinned Apple backend, not a proof.

## Fixed stdout example

[`stdout.rt`](stdout.rt) calls `core::darwin::write` once on fd 1. A full write
outputs `ABC` (three bytes, no newline) and returns 66. A short write returns 1
and a `write` result of -1 returns 2. There is no retry loop.

With the prerequisites above, emit just this example from the repository root:

```sh
work=$(mktemp -d)
/usr/bin/python3 -I rattle/reference/stage0/macos/test.py --emit-stdout "$ANTT" "$work/results"
```

This mode uses the pinned PR #3 `bootstrap/apple/core.rt`, `lower_main mac` and
`render_main mac` together. The regression's minimal core lacks `darwin`, and
its eight-byte entry check only covers leaf returns. The example skips the
storage patch and stops at `results/stdout/generated.s`. It does not run the
regression, check a proof or execute the generated code.

To link and run after reviewing the assembly:

```sh
example="$work/results/stdout"
/usr/bin/clang -arch arm64 "$example/generated.s" -o "$example/main"
/usr/bin/arch -arm64 "$example/main"
printf '\nexit: %s\n' "$?"
```

## Static allowlist example

[`allowlist.rt`](allowlist.rt) uses a pure `decision(id: u8)` function. Only
synthetic ID 7 is allowed (0). ID 9 is explicitly denied (1); all other IDs
are denied by default (2). `main` checks 7, 9 and 42 in order, returning
11, 12 or 13 on the first mismatch and 0 if all three checks pass.

Use the same pinned Apple pipeline as the stdout example. From the repository
root, with `TMPDIR` set to the scratch directory:

```sh
work=$(mktemp -d "$TMPDIR/allowlist.XXXXXX")
python3 -I rattle/reference/stage0/macos/test.py --emit-allowlist "$ANTT" "$work/results"
```

The generator exited 0 and printed:

```text
allowlist back-archive 0
allowlist back-extract 0
allowlist Probe 0
```

After reviewing `generated.s`, link and run:

```sh
cd "$work/results/allowlist"
TMPDIR="$PWD" clang -arch arm64 generated.s -o main
arch -arm64 ./main
printf 'exit: %s\n' "$?"
```

Both clang and the executable exited 0 without output; the shell printed
`exit: 0`. `otool -tvV main` showed only `mov` and `ret`: the renderer
resolved the fixed inputs during generation. This checks three examples,
not runtime input handling or a proof for every ID.

## Runtime allowlist example

The pinned PR #3 Darwin core and syscall table expose only `getpid`, `write`
and `close`. Use `lower_exports mac` and `render_exports linked mac` to export
[`decision.rt`](decision.rt) as `uint8_t decision(uint8_t)`. The C entry point
in [`caller.c`](caller.c) reads exactly one raw byte (0 through 255) from stdin
followed by EOF and returns the Rattle result. Empty input, extra bytes
(including a trailing newline) or a read error return 3. ASCII `7` is ID 55.

From the repository root with the prerequisites above, generate and link once:

```sh
src=rattle/reference/stage0/macos
work=$(mktemp -d "$TMPDIR/decision.XXXXXX")
python3 -I "$src/test.py" --emit-decision "$ANTT" "$work/results"
TMPDIR="$work" clang -arch arm64 "$src/caller.c" "$work/results/decision/generated.s" -o "$work/main"
otool -tvV "$work/main"
```

`_main` calls `_decision`, which compares the incoming `w0` against 7 and 9
and branches at runtime. Check the same executable for allow (0), explicit
deny (1), default deny (2) and malformed input (3):

```sh
python3 -I - "$work/main" <<'PY'
import subprocess, sys
for data, expected in [(bytes([7]), 0), (bytes([9]), 1), (bytes([42]), 2),
                       (b'', 3), (b'\x07\n', 3), (b'7', 2), (b'\x00', 2), (b'\xff', 2)]:
    p = subprocess.run(['/usr/bin/arch', '-arm64', sys.argv[1]], input=data,
                       capture_output=True, timeout=5)
    print(list(data), p.returncode)
    assert p.returncode == expected and not p.stdout and not p.stderr
PY
```

## Synthetic education policy (two runtime inputs)

[`education.rt`](education.rt) extends the runtime export example with
`uint8_t education(uint8_t app, uint8_t purpose)`. The targeted survey found the
existing fixed allowlist and one-byte runtime decision examples above; this
example reuses their pinned export pipeline and C input-shell pattern, adding
an independent classified-purpose input rather than repeating the allowlist.

App ID **7** is a synthetic stand-in for YouTube, not a real bundle identifier.
Purpose IDs are supplied by the caller: **0** pending classification, **1**
educational and **2** non-educational. No classification is performed here.

| App | Purpose | Result / process exit status |
| --- | --- | --- |
| 7 | 1 | 0: allow |
| 7 | 2 | 1: deny |
| 7 | 0 | 3: pending classification |
| 7 | 3 through 255 | 4: unsupported purpose |
| Any other byte | Any byte | 2: preserve existing behavior |

Pending and unsupported are separate symbolic outcomes; neither selects an
actual product default or causes an action. Preserve likewise reports an
outcome and does not implement any existing application's behavior.
[`education_caller.c`](education_caller.c) reads exactly two **raw bytes** and
EOF; malformed input or a read error returns **5**, distinct from all policy
outcomes. A trailing newline is an extra byte; ASCII `71` is app 55, purpose 49.
The shell only validates framing and calls Rattle; all policy decisions are in
Rattle.

From the repository root, using the already built `ANTT` and an authorized
scratch root `SCRATCH` (the final output directory must not exist):

```sh
/usr/bin/python3 -I -B rattle/reference/stage0/macos/education_test.py \
  "$ANTT" "$SCRATCH/education-results"
```

This invokes only `test.py --emit-education`, then links once and runs 16 cases
against that same arm64 Mach-O. It records `matrix.json` with the binary SHA-256,
inputs, expected/actual status and captured output, plus the emitter/link/format/
symbol/disassembly evidence. It checks the lid before each step and requires
`AppleClamshellState = No`. The old default regression and proof checking are
not invoked. The existing source prerequisites and pinned Apple commit still
apply; there is no installation or network fetch in generation.

### Observed validation, 2026-12-26

Work began at baseline `1d736f2faa6fa690e83596e73d1b21932ec5325f` with configured
model `openai/gpt-6.1-sol` and lid state `No`. The sparse working tree omitted
the skill and guide, but both were read directly from that baseline's Git
objects (`skills/rattle/SKILL.md` and `rattle/docs/GUIDE.md`).

Two independent fresh-output runs reproduced the same binary SHA-256 and
matrix results. Generation, linking, format, symbol and disassembly checks all exited 0.
All 16 matrix cases passed without stdout or stderr: the five YouTube cases
returned `0, 1, 3, 4, 4`; four other-app cases returned `2`; minimum/maximum
app IDs and ASCII input returned `2`; empty, one-byte, extra-byte and newline
inputs returned `5`. The tested Mach-O SHA-256 was
`e08f9b713a650c0df4f6f87d5814f5d475c24ecdc16304ae9179a3d5771c4024`.
Disassembly showed `_main` passing bytes in `w0`/`w1` and calling `_education`,
which compares app 7 and purposes 1, 2 and 0 at runtime. This was not a
compile-time evaluation of fixed input examples.

Boundaries: these are representative cases, not exhaustive verification of
all byte pairs or a compiler/ABI correctness proof. The read-error branch is
present but not fault-injected in the matrix. Input requires EOF and may block
if a caller leaves stdin open (each matrix process has a five-second timeout).
No real app data, model calls, device controls or production integrations are
used; no product default for pending classification is selected.

## Exhaustive education consistency and native-call microbenchmark

The targeted survey at baseline `5146a4dfcc4752e2cdff70c59fc485949a34bb1c`
found `education_test.py` (16 process-level examples) and the export ABI above;
there was no benchmark under `rattle/reference/stage0`. The new
`education_bench.py` reuses only `test.py --emit-education`, without running the
default regression, old acceptance suite or proof checks. No Rattle source or
export ABI is changed.

With the already built native `ANTT`, run from the repository root:

```sh
# SCRATCH is an authorized TMPDIR/opencode directory; results must be new.
TMPDIR="$SCRATCH" /usr/bin/python3 -I -B \
  rattle/reference/stage0/macos/education_bench.py \
  "$ANTT" "$SCRATCH/education-bench-run1"
TMPDIR="$SCRATCH" /usr/bin/python3 -I -B \
  rattle/reference/stage0/macos/education_bench.py \
  "$ANTT" "$SCRATCH/education-bench-run2"
```

The driver requires an open lid before generation and each subsequent step,
and monitors it while subprocesses run. All generated source snapshots,
assembly, executables and local logs stay under the requested scratch output.
It links `education_bench.c`, the independent `education_reference.c` and the
unaltered generated assembly using Apple clang `-arch arm64 -O2 -fno-lto`.
Both policies have exactly `uint8_t (uint8_t, uint8_t)` ABI. In one process,
the harness calls both for each ordered raw-byte pair, app 0..255 and purpose
0..255, counting individual mismatches before any timing. This bypasses stdin
framing, so malformed-input behavior remains covered by the existing examples.

The same noinline batch runner then loads a volatile function pointer once
and performs indirect native calls over the same two byte arrays in the same
order. The C implementation is noinline in a separate translation unit, with
LTO disabled. Every return contributes to an escaping volatile checksum;
each measured batch must equal **33,683,456**. Disassembly was inspected:
the inner loop has two `ldrb` argument loads into `w0`/`w1`, `blr x22`, an
accumulating add and a backedge, and both policy symbols contain runtime code.
This prevents constant folding or elimination of the policy calls.

After 16 warmup passes per policy, each of 12 paired samples makes 256 complete
passes (**16,777,216 calls per policy**), alternating Rattle-first/C-first.
`CLOCK_MONOTONIC_RAW` encloses only the batch, including its common loop,
array loads, indirect call and checksum overhead. Process startup, generation,
linking, exhaustive comparison, warmup, stdin and printing are outside timing.
There is no overhead subtraction, CPU pinning or frequency control. Uniform
byte enumeration heavily weights the preserve path (255/256 of app IDs),
and is not a representative workload for any product.

### Observed repetition, 2026-12-26

Model `openai/gpt-6.1-sol`, lid `AppleClamshellState = No`, Apple M5,
macOS 26.7.3 (25G342), Apple clang 21.0.0 (clang-2100.3.34.2).
Two fresh-output invocations passed emission, linking, arm64 format, symbols,
execution and unchanged-binary checks. Both independently reported:

```text
pairs=65536 mismatches=0 histogram=1,1,65280,1,253
sha256=865609515ede115c4bcef0e4d5a12a6dbe9ee129a6bdcddf985750013d40daf8
```

Histogram entries correspond to results 0, 1, 2, 3 and 4. All 48 timed
batches returned the expected checksum. Below are all samples in ns/call;
even samples run Rattle first, odd samples C first.

| Sample | Run 1 Rattle | Run 1 C | Run 2 Rattle | Run 2 C |
| --- | ---: | ---: | ---: | ---: |
| 0 | 1.489875 | 1.367636 | 1.289921 | 1.051359 |
| 1 | 0.840659 | 1.020422 | 0.724298 | 0.840460 |
| 2 | 0.723183 | 0.674109 | 0.675698 | 0.673888 |
| 3 | 0.674543 | 0.674074 | 0.675142 | 0.677223 |
| 4 | 0.675085 | 0.673880 | 0.674454 | 0.675509 |
| 5 | 0.681706 | 0.674963 | 0.676957 | 0.682687 |
| 6 | 0.682617 | 0.675773 | 0.675167 | 0.678572 |
| 7 | 0.675763 | 0.675316 | 0.675959 | 0.677447 |
| 8 | 0.677474 | 0.674742 | 0.676418 | 0.680203 |
| 9 | 0.674814 | 0.675961 | 0.676629 | 0.674486 |
| 10 | 0.676652 | 0.674553 | 0.675164 | 0.675683 |
| 11 | 0.676642 | 0.674347 | 0.674966 | 0.676731 |

**Conclusion is limited to consistency:** all 65,536 byte pairs match the
independent C rules in both runs. Timing has substantial initial drift despite
warmup, and the small later differences change direction between runs. These
samples do not establish a speed advantage or equivalence and cannot be
extrapolated from this single-machine microbenchmark to a product. This is
synthetic policy testing only, with no real data, services or classification.
The binary hash is a local reproducibility observation, not a cross-toolchain
promise. Local `bench-results.out` and `bench-code.out` preserve detailed evidence;
logs contain paths and should remain local.

## Two-file education policy

```sh
/usr/bin/python3 -I -B rattle/reference/stage0/macos/test.py \
  --check-education-modules "$ANTT" "$SCRATCH/education-modules-run1"
```

Use a fresh output directory. In `education_modules/`, `education.rt` exports
`education` and calls `purpose.rt` via `purpose::classify` only for synthetic
app 7. The driver passes the root and child as separate files in one crate to
the pinned Apple `lower_exports`. `--emit-education` still uses the original
single file. The ARM64 host compares every byte pair with `education_reference.c`
without timing. Pending returns 3, unknown purposes return 4, and other apps
always return 2. Expected `pairs.out`:

```text
pairs=65536 mismatches=0 histogram=1,1,65280,1,253
```

## Indexed education policy versus branches

```sh
/usr/bin/python3 -I -B rattle/reference/stage0/macos/test.py \
  --check-education-index "$ANTT" "$SCRATCH/education-index-run1"
```

Use a fresh output directory for each run. This builds the original `education.rt`
as in `--emit-education` and applies the existing `--check-pick` storage patch
only to the backend copy for `education_index.rt`. Only app 7 with purpose < 3
indexes `[3, 0, 1]` (pending, allow, deny). Other purposes for app 7 return 4;
all other apps return 2. `education_bench.c` with `CHECK_INDEX` compares the two
Rattle exports in one ARM64 process, skipping the timing loop and C reference.
Two fresh runs produced identical corresponding objects and executables:

```text
education: code=108 bytes data=0 bytes
education_index: code=124 bytes data=0 bytes
pairs=65536 mismatches=0 histogram=1,1,65280,1,253
```

`size -m` found only `(__TEXT, __text)` in each policy object, excluding the
host and object headers. In `code.out` the indexed export checks the purpose,
then guards the full `usize` with `cmp` and `b.lo` over `udf` before selection.
The three entries become comparisons and immediates, adding 16 code bytes and
no separate table.

## Swift macOS host with a minimal C ABI

The targeted survey at baseline `ebcbb07a5e1b0425ba8932e79bffbf6a8a9dbb28`
found the fixed, stdin-driven C and native C benchmark bridges above, but no
Swift host in this directory. [`education.h`](education.h) declares only
`uint8_t education(uint8_t app, uint8_t purpose)` (plus its standard integer
header and include guard). Swift's C importer maps these bytes to `UInt8` and
supplies the C calling convention. There is no C wrapper implementation.
[`education_swift.swift`](education_swift.swift) calls the linked Rattle
function directly six times within a single process.

Reuse the unchanged `education/generated.s` retained by a previously validated
education run. No saved standalone object was present in the inspected export
output, so the driver assembles that existing export into `education.o` with
Apple clang and links the object directly with `swiftc`. It does not invoke
AnTT, regenerate Rattle, run the old regression, run a proof or install tools.

From the repository root, set `ASSEMBLY` to that validated assembly and `SCRATCH`
to an authorized TMPDIR/opencode scratch directory. Both output directories
must be new; the original assembly and previous evidence are preserved.

```sh
src=rattle/reference/stage0/macos
/usr/bin/xcrun swiftc --version
/usr/bin/python3 -I -B "$src/education_swift.py" "$ASSEMBLY" "$SCRATCH/swift-run1"
/usr/bin/python3 -I -B "$src/education_swift.py" "$ASSEMBLY" "$SCRATCH/swift-run2"
```

The essential bridge commands, performed by the driver, are:

```sh
clang -arch arm64 -c "$ASSEMBLY" -o "$work/education.o"
xcrun swiftc -module-cache-path "$work/module-cache" \
  -import-objc-header "$src/education.h" "$src/education_swift.swift" \
  "$work/education.o" -o "$work/education-swift"
arch -arm64 "$work/education-swift"
```

Here `work` is an existing authorized output directory. Despite the compiler
option's name, the imported header is ordinary C and contains no Objective-C
declarations. The driver checks lid state before and after every subprocess
and during longer steps, requires arm64 Mach-O object/executable formats, and
records versions, symbols, disassembly, output and hashes locally. It also
requires a defined `_education` symbol and a direct `bl _education` instruction.
Local logs contain paths and are not intended for publication.

### Observed validation, 2026-12-26

Configured model `openai/gpt-6.1-sol`; initial `AppleClamshellState = No`.
The existing Apple command line tools provided Swift 6.4
(`swiftlang-6.4.0.34.1`, target `arm64-apple-macosx26.0`). Two fresh-output runs
passed compilation, linking, format, direct-call and execution checks, with
identical output:

```text
educational-allow app=7 purpose=1 result=0
noneducational-deny app=7 purpose=2 result=1
other-app-preserve app=9 purpose=1 result=2
pending-classification app=7 purpose=0 result=3
unsupported-purpose app=7 purpose=255 result=4
other-app-pending-preserve app=9 purpose=0 result=2
same-process cases=6 passed
```

Both runs produced these SHA-256 values:

| Artifact | SHA-256 |
| --- | --- |
| Existing export assembly | `6e38420d8ea2c7687d637ed7a4fbfa9bd103567e4e8477d37d91a81362a6598b` |
| Assembled export object | `8b28b8746b4eb81c1b55b2e2a09292f203b85109aa53c401f9bbd793a0a4cc5d` |
| Linked Swift host | `f1fd44bec33521b0fd3d14502d07edd855697c2cda026213db8e2a0341a693dc` |

This demonstrates a macOS ARM64 Swift host calling the existing Rattle policy
in-process through this two-byte C ABI. The representative Swift cases are not
an exhaustive ABI test or a compiler correctness proof. The earlier exhaustive
C result is retained evidence, not a newly executed test here. All inputs are
synthetic; purpose is caller-supplied, pending remains symbolic, and preserve
does not implement another application's behavior. No real data, services,
classification, OS enforcement, UI integration or iPadOS deployment was tested.
The hashes are local repeatability observations, not cross-toolchain promises.

## Static education library linked by Swift

A targeted survey at baseline `e5a37a9c5ffb10bc0244e303f40b6c99eeb09dd4`
found direct object linkage above, but no static archive driver under
`rattle/reference/stage0`. [`education_static.py`](education_static.py) reuses
the same validated export assembly, unchanged [`education.h`](education.h),
and independent six-case [`education_swift.swift`](education_swift.swift) host.
Apple clang assembles the export and Apple `libtool -static` packages that
object as `libeducation.a`. Swift links **only the archive**, rather than the
loose export object. No Rattle compiler, AnTT, package manager or downloaded
toolchain is needed for this retained-assembly check.

With `ASSEMBLY` pointing to an already validated `education/generated.s`,
`SCRATCH` an existing authorized temporary root, and the lid open:

```sh
src="$PWD/rattle/reference/stage0/macos"
/usr/bin/python3 -I -B "$src/education_static.py" "$ASSEMBLY" "$SCRATCH/static-run1"
/usr/bin/python3 -I -B "$src/education_static.py" "$ASSEMBLY" "$SCRATCH/static-run2"
```

Both output directories must be new. The underlying Apple-tool link recipe,
inside an existing fresh output directory, is:

```sh
/usr/bin/clang -arch arm64 -c "$ASSEMBLY" -o education.o
ZERO_AR_DATE=1 /usr/bin/xcrun libtool -static -o libeducation.a education.o
/usr/bin/ar -t libeducation.a
/usr/bin/lipo -archs libeducation.a
/usr/bin/nm -g libeducation.a
/usr/bin/nm -u education.o
/usr/bin/xcrun swiftc -module-cache-path "$PWD/module-cache" \
  -import-objc-header "$src/education.h" "$src/education_swift.swift" \
  libeducation.a -o education-swift
/usr/bin/file education.o education-swift
/usr/bin/nm -n education-swift
/usr/bin/otool -tvV education-swift
/usr/bin/arch -arm64 ./education-swift
```

The driver retains command output and a hash summary locally, checks lid state
around subprocesses, and verifies a sole `education.o` payload (allowing Apple's
`__.SYMDEF SORTED` index), archive architecture exactly `arm64`, defined
`_education` in the archive and host, no undefined object dependencies, and
a direct `bl _education` in the executable. It also checks unchanged assembly
and executable hashes. Logs and build products should stay local.

### Observed static-library validation, 2026-12-26

Actual model `openai/gpt-6.1-sol`; initial `AppleClamshellState = No`.
Two fresh-output runs passed all checks and the same six cases shown above.
Assembly, object and executable hashes matched the preceding Swift table.
Both static archives had SHA-256
`893849e0f3f5a0b8a8c1717747a8e46e789cacab2d02ce7aa2cea7ef4b8a26f7`.
`ZERO_AR_DATE=1` makes archive member dates deterministic; earlier exploratory
runs without it produced different archive hashes despite identical object,
executable and results. The first membership check also exposed Apple's
symbol-table member, now explicitly recognized by the driver.

This is a macOS ARM64 static archive and same-process C-ABI integration check
using the installed Apple tools. It does not establish iOS/iPadOS compatibility,
device deployment, a universal binary, a framework/XCFramework, app signing or
OS-level enforcement. A static archive alone carries neither a Swift module
nor a portable deployment-target guarantee; consumers supply the header and
must rebuild and validate for their own SDK, target and ABI. The policy still
uses synthetic caller-supplied bytes and performs no classification. These
six cases and local repeatable hashes are not a proof or exhaustive ABI test.

## Offline Swift Package consumer of the retained static library

At baseline `b2767cc14e5be1902b9f2e0c309c5ba9cc5c5894`, the targeted
survey found the static archive, public C header and Swift cases above, but no
tracked `Package.swift` or module map. [`education_swiftpm.py`](education_swiftpm.py)
creates two minimal local packages in a fresh authorized scratch directory:

* `Education` exposes a `CEducation` system-library product with the unchanged
  `education.h` and a Clang module map containing `link "education"`.
* Independent `Host` declares `.package(path: "../Education")`, depends on that
  product, and prepends `import CEducation` to the existing six-case Swift host.

There is no C implementation shim or Swift wrapper. The retained `libeducation.a`
is copied unchanged into `Education/lib`; it is not rebuilt or regenerated.
The consumer supplies the archive search path explicitly with
`-Xlinker -L.../Education/lib`. A system-library target and its module map expose
declarations and the link name, but do not automatically distribute or locate
the archive. This is a local integration recipe, not a self-contained remote
binary package or a new repository-wide Swift Package.

From the repository root, set `ARCHIVE` to a previously validated static library
and `SCRATCH` to an existing authorized temporary root:

```sh
src=rattle/reference/stage0/macos
/usr/bin/python3 -I -B "$src/education_swiftpm.py" "$ARCHIVE" "$SCRATCH/package-run1"
/usr/bin/python3 -I -B "$src/education_swiftpm.py" "$ARCHIVE" "$SCRATCH/package-run2"
```

Each output directory must be new. The script uses the installed `xcrun swift
build`, only a local path dependency, explicit scratch/cache directories,
`--arch arm64`, and `--disable-sandbox`. It obtains the executable directory via
`--show-bin-path` instead of assuming a particular SwiftPM build-system layout.
Manifests use tools version 6.0 and default to `.macOS("26.0")`; the `.v26` constant requires
PackageDescription 6.2 and is unavailable to a 6.0 manifest even with Swift 6.4.
No dependency embeds unsafe build flags. The driver checks lid state around
commands, arm64 archive/host formats, the imported module and supplied search
path in verbose build output, defined `_education`, a direct `bl _education`,
actual execution, and unchanged source/copied archive and executable hashes.

### Observed package validation, 2026-12-26

Actual model `openai/gpt-6.1-sol`; `AppleClamshellState = No`. Two independent
fresh-output final builds using installed Apple Swift 6.4 passed all six
same-process cases, each ending `same-process cases=6 passed`. The unchanged
input archive SHA-256 was
`893849e0f3f5a0b8a8c1717747a8e46e789cacab2d02ce7aa2cea7ef4b8a26f7`.
Header SHA-256 was
`87cd2feb531263e9ebdc79f12f440cfe7d44fb5353584b312e5eb61e3c0fd54d`.
Host hashes differed across fresh directories; these debug builds include
local build context, so the result is reproducible behavior, not byte-identical
host artifacts. Verbose output showed SwiftPM using the installed Apple build
system, importing the module map and linking with the requested library search
path. The module's link directive is handled by autolinking; a literal
`-leducation` need not appear in the printed Swift driver command.

The final host's load commands reported macOS (platform 1), minimum OS 26.0
and SDK 26.0; compiler commands selected the installed MacOSX27.0 SDK. Dynamic
dependencies contained system/Swift libraries and no `libeducation` dylib.
The installed linker also emitted missing optional CommandLineTools search-path
warnings while succeeding. Initial manifest and evidence-path/check failures
are retained locally alongside successful runs.

Only ARM64 macOS execution on this host was validated. The declared minimum
is conservative, not a test on macOS 26.0 or a portability guarantee for the
retained object. No Intel, Linux, iOS/iPadOS, simulator, device, signing workflow,
framework/XCFramework or remote dependency distribution was validated. These
are synthetic caller-supplied bytes, with no classification or OS enforcement.
No tool installation, Rattle/AnTT invocation, old acceptance or proof run,
model/API call or real device connection was involved. Generated manifests,
paths, logs, caches and binaries remain in local scratch storage.

### Offline four-export archive and SwiftPM smoke test

From the repository root, set `OBJECT` to the validated **macOS arm64**
`web/education.o` from a native approval-grade build (not a simulator object).
Set `SCRATCH` to an existing authorized temporary directory. With the lid open,
use the installed Apple tools and the same two local packages as above:

```sh
src=rattle/reference/stage0/macos
out=$(mktemp -d "$SCRATCH/four-repro.XXXXXXXX") || exit 1
/usr/bin/xcrun vtool -show-build "$OBJECT"
ZERO_AR_DATE=1 /usr/bin/xcrun libtool -static -D -o "$out/libeducation.a" "$OBJECT"
/usr/bin/ar -t "$out/libeducation.a"
/usr/bin/lipo -archs "$out/libeducation.a"
/usr/bin/nm -gU "$out/libeducation.a"
/usr/bin/python3 -I -B "$src/education_swiftpm.py" --four-exports \
  "$out/libeducation.a" "$out/package"
```

Expect platform `MACOS`, one `education.o` payload plus the archive index,
architecture `arm64` and four definitions: `_education`, `_approval_permit`,
`_approval_grade_permit` and `_replay_matches`. The Debug consumer passes
`-Xcc -DNATIVE_APPROVAL -Xcc -DNATIVE_GRADE -Xcc -DNATIVE_REPLAY` to import
all four declarations from the public `education.h`. It links only the archive.
The driver checks each linked definition and direct call. Look for
`same-process cases=6 passed` followed by `four-export smoke: PASS` in the
results. The additional checks exercise approval, unknown grade rejection and
a replay session differing only in bit 63.

This smoke test is separate from the earlier 1,938-check offline Debug run.
By default the driver builds Debug for macOS 26.0. To target 13.0 with the
same archive marked `minos 13.0`, use fresh outputs for each configuration:

```sh
for config in debug release; do
  /usr/bin/python3 -I -B "$src/education_swiftpm.py" --four-exports \
    --macos-deployment-target 13.0 --configuration "$config" \
    "$out/libeducation.a" "$out/package-$config" || exit 1
done
```

`--macos-deployment-target MAJOR.MINOR` sets both package manifests. Use
11.0 or later and at least the highest macOS minimum among the archive's
objects. The driver rejects lower targets before writing either manifest,
checks the linked host's Mach-O minimum against the requested version, and
records both minima and the configuration in `summary.json`.

On ARM64 macOS 26.7.3, both configurations passed the six cases and four-export
smoke test with `minos 13.0`. The default six-case run retained `minos 26.0`.
These are deployment markers; macOS 13 execution was not tested.

## Synthetic playback event replay in Swift

The targeted survey at baseline `46bcb31a0c39b6a754ac570251b26eec8c3f693b`
found the six direct Swift calls above, but no playback-event correlation or
replay under this Stage 0 macOS directory. [`education_replay.swift`](education_replay.swift)
adds a serial synthetic event stream. Swift associates each request with a
monotonically increasing playback session, request number and synthetic video
ID. Every play starts a new session, including a return to the same video ID;
a retry supersedes the request within its session. Classification events must
echo the complete current token. Mismatched, superseded and completed tokens
are rejected before calling the policy, including conflicting duplicate results.

Swift owns **event correlation**; the unchanged linked Rattle `education`
export owns **purpose policy**. Starting a play or retry calls `education(app, 0)`
to retain its symbolic pending/preserve result. A purpose-0 notification does
not complete a request. The first matching nonzero result calls Rattle and
completes that request, including the existing unsupported-purpose outcome.
The `decisions` counter counts accepted completed results, not device actions;
none of these outcomes implements enforcement or chooses a product default.

[`education_replay.py`](education_replay.py) reuses the existing Swift link and
evidence driver with the replay host. Supply the unchanged previously validated
assembly and a new output directory in authorized scratch storage:

```sh
src=rattle/reference/stage0/macos
/usr/bin/python3 -I -B "$src/education_replay.py" "$ASSEMBLY" "$SCRATCH/replay-run1"
/usr/bin/python3 -I -B "$src/education_replay.py" "$ASSEMBLY" "$SCRATCH/replay-run2"
```

### Observed repetition, 2026-12-26

Actual model `openai/gpt-6.1-sol`; initial `AppleClamshellState = No`.
Two independent fresh-output runs passed all 18 replay checks, arm64 Mach-O
object/host checks, the defined `_education` symbol check and direct
`bl _education` check. Both ended with:

```text
accepted-result-and-call-count passed
synthetic replay checks=18 passed
```

The assertions cover A's late result while B is pending and after B's decision,
identical/conflicting duplicate B results, returning to A with a new session,
an old A result with the same video ID, incorrect request/video tokens, a retry
superseding an outstanding request, pending notifications and current matching
allow/deny/unsupported/preserve results. Rejected events must leave the entire
current playback, policy-call count and completed-result count unchanged.
There are four accepted completed results and ten actual Rattle calls, including
the six play/retry pending-state calls. Both runs produced identical output and
these SHA-256 values:

| Artifact | SHA-256 |
| --- | --- |
| Existing export assembly | `6e38420d8ea2c7687d637ed7a4fbfa9bd103567e4e8477d37d91a81362a6598b` |
| Assembled export object | `8b28b8746b4eb81c1b55b2e2a09292f203b85109aa53c401f9bbd793a0a4cc5d` |
| Linked replay host | `92b1dce78db8c3bfec0f533ede4630289d2b0a03d0a80fb25e9ba6b398bdd9f6` |

Boundaries: this is a deterministic serial replay, not a concurrent callback
adapter or exhaustive event-order proof. Tokens are process-local, checked
integer increments trap rather than wrap, and no persistence/restart identity
scheme is implemented. A completed request is first-result-wins; revising it
requires a new request. These are synthetic adapter semantics, not a decision
about real classification retries or product defaults. All purpose values are
synthetic caller inputs. No real devices, business data, APIs or models were
used; no old acceptance tests, regeneration or proof checks were run. Local
logs, disassembly, binaries and per-run summaries remain in scratch storage;
the hashes describe local repeatability, not a cross-toolchain guarantee.

### Independent AnTT check of stale results

From the repository root, with `ANTT` pointing to the existing checker:

```sh
"$ANTT" check --no-cache -j 1 --memory-limit 512MiB rattle/reference/stage0/macos/replay_model/src
```

This checks just [one module](replay_model/src/Lib.antt) with the native `nat`
extension (17 declarations admitted, zero rejected, zero holes). `stale_preserves`
states that for any policy, state, token and purpose, a missing playback or a
token mismatch returns the identical state, including both counters, and
`silent`. `stale_examples` checks session, request number and video mismatches
separately. `current_emits` checks that matching unfinished B with purpose 1
stores and emits the policy result, marks B complete and increments both counters.

The model describes one serialized `Replay.receive` at `bd0181e2726c874cd12769562d9ae565f46021d8`.
It uses natural numbers for video equality classes and numeric fields, omits
token generation and overflow, and treats policy as a pure function. The Swift
host calls the Rattle export; it neither runs this model nor has a checked
equivalence to it. The theorem covers the specification only.

### Native session and request matching

Use the pinned Apple backend described above, the existing `ANTT` binary and
a scratch directory with fresh output names. From the repository root:

```sh
src=rattle/reference/stage0/macos
/usr/bin/python3 -I -B "$src/test.py" "$ANTT" "$SCRATCH/dual" --emit-replay
/usr/bin/python3 -I -B "$src/education_replay.py" --native-match \
  "$SCRATCH/dual/replay/generated.s" "$SCRATCH/native"
/usr/bin/otool -tvV "$SCRATCH/native/education.o"
```

`--emit-replay` combines the unchanged `education.rt` with [replay.rt](replay.rt)
in one input. `--native-match` makes `Replay.receive` call `Request.matches`,
which passes both full `UInt64` pairs to `replay_matches` and compares video
strings in Swift. Swift still rejects completed requests and purpose zero before
calling `education`. Without the flag the original single-export replay uses
Swift equality (18 checks passed).

The arm64 run passed 23 checks. The driver checked linked definitions and direct
calls to both exports (`host-symbols.out`, `host-code.out`). The matcher used
`cmp x0, x2` and `cmp x1, x3`. With A and B represented by video IDs 1 and 2,
the three `stale_examples` substitutions and two additional bit-63 flips on
B's session or request each preserved playback and both counters. Matching B
with purpose 1 returned allow and advanced calls/decisions from 2/0 to 3/1,
as in `current_emits` with `policy 7 1 = 0`. These are executable tests against
the independent model. No checked refinement connects `stale_preserves` to
the Rattle source, generated code, FFI or Swift state transition.

### Checking the two numeric fields on the actual MIR

```sh
src=rattle/reference/stage0/macos
/usr/bin/python3 -I -B "$src/test.py" "$ANTT" "$SCRATCH/mir" --check-replay-mir
shasum -a 256 "$SCRATCH/mir/replay/Lower.out" "$SCRATCH/mir/replay/generated.s"
```

This uses the same combined input as `--emit-replay` and the pinned Apple
`lower_exports mac`. Following the Apple `build.sh` procedure, the driver
retains the normal form in `Lower.out` and inserts the complete `accepted`
payload into [ReplayMir.antt.in](ReplayMir.antt.in). The renderer and theorem
use that same `mir`. The `exports` equality checks that `replay_matches` is
entry 39. `ReplayMir.log` records a separate `antt check --no-cache` of
`back/rattle/bootstrap/apple/src/Probe.antt` (9 declarations admitted, zero
rejected, zero holes; native `nat`, `char`, `string`).

For all four inputs below 2^64, `correct` proves that `Darwin.pure_run` on
the MIR invocation returns the `u8` given by `ReplayModel.id_byte`, shared
with the model's `matches`. `spec` and `matches_iff` establish that this byte
is 1 exactly when both session and request number agree, and 0 otherwise.
The theorem starts at the concrete MIR. Source lowering and reinsertion are
build steps; the proof does not cover video equality, Swift, FFI, the policy
or ARM64 execution.

The same check includes `stale_replay`. For any active playback and incoming
request with 64-bit IDs, a different session or request number implies both
that the concrete MIR returns `u8` zero and that the modeled `receive` returns
the original state and `silent`. Both conclusions use the same `id_byte = 0`
fact. `rejected_ids` reduces the model's full match to false regardless of
video IDs, then applies `stale_preserves`. Policy, purpose, completion status,
prior result and counters are arbitrary. As a positive control, `current_replay`
pairs MIR result 1 for matching B with `current_emits` for purpose 1.

This composition assumes the host passes the current and incoming IDs in
order, interprets the returned byte correctly, compares videos consistently
with the modeled IDs, and serializes policy calls and updates as modeled.
It does not verify that Swift implements those steps.

At `176c64dac8cf5e7102ecdb03886d26234dae5283` the two runs had identical
`Lower.out` (SHA-256 `3ef6eefe5305568ad4ec44d423f10b30f268fee3c3a9f86d00a4860ed43e4395`).
`generated.s` matched the earlier native replay input byte for byte
(`005e6f344e7e1b4e60be75c80fa22c03142158b7f89f3d7fbf85fa37478f277c`).

## Controlled concurrent synthetic replay

The targeted survey at baseline `306d67dfe7bf68c3b6c904d9656d41f5ea7e59ed`
found that `education_replay.swift` explicitly assumed a serial event stream.
[`education_concurrent.swift`](education_concurrent.swift) wraps that same `Replay`
state machine in `ConcurrentReplay`, a Swift actor. Token validation, the existing
linked Rattle `education` call and state commit have no intervening suspension.
Swift handles event identity and isolation; Rattle still supplies every policy
result. The serial checks have a conditional entry point so the concurrent host
can reuse the state machine without executing the earlier checks.

[`education_concurrent.py`](education_concurrent.py) reuses `education_swift.py`
and the previously validated export assembly. From the repository root:

```sh
# ASSEMBLY is the existing validated education/generated.s; do not regenerate it.
# SCRATCH is an authorized TMPDIR/opencode directory; each output must be new.
/usr/bin/python3 -I -B rattle/reference/stage0/macos/education_concurrent.py \
  "$ASSEMBLY" "$SCRATCH/concurrent-run1"
/usr/bin/python3 -I -B rattle/reference/stage0/macos/education_concurrent.py \
  "$ASSEMBLY" "$SCRATCH/concurrent-run2"
```

The runner uses Swift 6 language mode and complete strict-concurrency checking,
checks the lid before each step and links the same-process arm64 export. It
checks object/executable format, the defined `_education` symbol, a direct
`bl _education`, unchanged input/executable hashes and the final success marker.
It invokes neither generation nor the old acceptance/proof suites.

Continuation gates park every participant before release; no `sleep`, polling,
timeout-based scheduling or expected winning callback is used. Each of 64 rounds
contains these eight scenarios:

1. Sixteen identical callbacks: exactly one completed result and one completion
   policy call; all subsequent callbacks preserve the entire snapshot.
2. Sixteen conflicting allow/deny callbacks: either legal winner is accepted,
   exactly once, and the stored Rattle result matches that winner.
3. Switching A to B: two waves of sixteen old callbacks are released while B is
   pending and after B's decision, preserving playback and both counters.
4. Returning to the same video with a new session: the same two-wave checks.
5. Retrying within one session: the same two-wave checks for the superseded request.
6. A callback racing a video switch: either actor order is legal; the new pending
   state survives, the new decision is accepted, and a later old callback is inert.
7. A callback racing a retry: the same legal-order and stale-result invariants.
8. Fifteen pending notifications racing one completed callback: only the completed
   callback is accepted and only it makes a completion policy call.

### Observed validation, 2026-12-26

Actual model `openai/gpt-6.1-sol`; initial `AppleClamshellState = No`.
Two independent fresh-output final runs passed all 512 scenario executions,
compilation, linking, format, symbol and direct-call checks. Both ended with:

```text
controlled concurrent scenarios=8 rounds=64 passed
```

After resuming from the lid-closed pause, two more fresh-output concurrent-only
runs rebuilt the current sources and reproduced all three hashes below and the
same success marker. This ties the retained earlier evidence to the current
implementation without rerunning the earlier acceptance or proof checks.

| Artifact | SHA-256 |
| --- | --- |
| Existing export assembly | `6e38420d8ea2c7687d637ed7a4fbfa9bd103567e4e8477d37d91a81362a6598b` |
| Assembled export object | `8b28b8746b4eb81c1b55b2e2a09292f203b85109aa53c401f9bbd793a0a4cc5d` |
| Linked concurrent host | `010b5dd69739d511b39740cb61f538492cb21e8d33ad8093b66d858577f962b0` |

The earlier serial entry point was typechecked only, not executed. An initial
build exposed Swift's rejection of top-level expressions even in the inactive
conditional branch under `-parse-as-library`; the conditional serial entry point
fixes that integration issue. Initial and final local evidence is retained.

Boundaries: these are controlled synthetic callback/transition scenarios, not an
exhaustive scheduler exploration, a data-race detector run or a formal proof.
Gates force stale callbacks on both sides of the new decision; unconstrained
transition races do not require both actor orders to occur. Requests remain
process-local and checked integer increments trap on overflow. Callers must use
the actor to obtain isolation; this is not a real UI/device integration. Pending,
unsupported and preserve remain symbolic results, and first-result-wins is only
the existing synthetic replay convention, not a product default. No real devices,
business data, APIs or models were connected. Logs, paths, module caches, objects,
binaries and summaries stay in authorized local scratch storage; these hashes
establish local repeatability rather than a cross-toolchain guarantee.

## iOS Simulator arm64 object only (no SDK)

At baseline `d3354e85c473990698d053b4af5313070ccca1f1`, the existing
`--emit-education` command selects macOS and linked output. For a simulator
**relocatable object**, use the same pinned PR #3 backend (`APPLE` above),
the existing `education.rt`, and select `simulator` and `relocatable` before
evaluation. Do not retarget previously generated macOS assembly as evidence
of simulator lowering.

Prerequisites are the already-local pinned source objects, a compatible native
`ANTT`, Python 3.9+, and Apple clang/`file`/`otool`/`nm`. No iPhoneSimulator SDK
is needed to assemble this self-contained, header-free export with `-c`.
Run from the repository root with the lid open; set `ANTT` to the existing
executable and `WORK` to a new, independent authorized scratch directory:

```sh
export WORK=$(mktemp -d "${TMPDIR%/}/opencode/ios-object.XXXXXXXX")
/usr/bin/python3 - <<'PY'
import hashlib, os, re, sys
from pathlib import Path

sys.path.insert(0, str(Path('rattle/reference/stage0/macos').resolve()))
import test as p

p.check_lid()
d = Path(os.environ['WORK']).resolve(strict=True)
antt = str(Path(os.environ['ANTT']).resolve(strict=True))
assert not any(d.iterdir()), 'WORK must be empty'
os.environ.update(TMPDIR=str(d), JOBS='1', RAYON_NUM_THREADS='1', OMP_NUM_THREADS='1')
for key in list(os.environ):
    if key.startswith('DYLD_'):
        del os.environ[key]
assert p.APPLE == 'ddc716f99270bf677b37b4ac7c32371ebed834c1'
back = p.export(d, 'back', p.APPLE, [
    'rattle/bootstrap/apple', 'rattle/logic/ownership',
    'rattle/logic/linux/inputs', 'rattle/logic/assertions', 'antt/port',
    'rattle/antt/port', 'rattle/compiler/backend/refinement/behavior'])

def nf(name, root, body):
    body = body.replace('use mac\n', 'use simulator\n')
    body = body.replace('use linked\n', 'use relocatable\n')
    body = body.replace('lower_exports mac ', 'lower_exports simulator ')
    body = body.replace('render_exports linked mac mir',
                        'render_exports relocatable simulator mir')
    assert 'lower_exports simulator ' in body
    assert 'render_exports relocatable simulator mir' in body
    module = 'src/Probe.antt'
    (root / module).write_text(body)
    return p.run(d, name, [antt, 'nf', '--whole', '-j', '1', '--step-limit',
        '400000000000', '--memory-limit', '4GiB', '--process-memory', '4GiB',
        module, 'value'], cwd=root, timeout=180)

source = Path(p.__file__).with_name('education.rt').read_bytes()
asm = p.render_example(back / 'rattle/bootstrap/apple', nf, source, exports=True)
(d / 'education.s').write_text(asm)
p.check_lid()
p.run(d, 'assemble', ['/usr/bin/clang', '-target', 'arm64-apple-ios14.0-simulator',
    '-c', '-x', 'assembler', 'education.s', '-o', 'education.o'])
for tag, args in [('file', ['file']), ('header', ['otool', '-hv']),
                  ('load', ['otool', '-l']), ('symbols', ['nm', '-g'])]:
    print(p.run(d, tag, ['/usr/bin/' + args[0], *args[1:], 'education.o']))
header = (d / 'header.out').read_text()
load = (d / 'load.out').read_text()
symbols = (d / 'symbols.out').read_text()
assert re.search(r'MH_MAGIC_64\s+ARM64\s+ALL\s+\S+\s+OBJECT\b', header)
assert re.search(r'cmd LC_BUILD_VERSION\s+cmdsize \d+\s+platform 7\s+minos 14\.0\s+sdk n/a', load)
assert re.search(r'^0+ T _education$', symbols, re.M)
assert re.search(r'\bnundefsym 0\b', load)
obj = (d / 'education.o').read_bytes()
code = bytes(map(int, re.search(r'\.byte ([0-9,]+)', asm)[1].split(',')))
size, offset = re.search(
    r'sectname __text\s+segname __TEXT\s+addr \S+\s+size (\S+)\s+offset (\d+)', load).groups()
assert len(code) == int(size, 16)
assert code == obj[int(offset):int(offset) + len(code)]
print('matching __text bytes:', len(code))
print('object SHA-256:', hashlib.sha256(obj).hexdigest())
p.check_lid()
PY
```

The scratch parent must already exist and be authorized. This invokes only
generation and object assembly, not the default regression or proof checks.
The helper archives with lazy fetching disabled, and preserves the exported
tree, generated probe, assembly, object and per-command evidence locally.

### iOS device arm64 object only (no SDK)

At `66ef26f7685c8dabfc5aebd59e06b6a32a8a66e7`, use the simulator recipe above
with a fresh `WORK` and these changes **before** running it:

1. After the empty-directory assertion, add `(d / 'empty').mkdir()` and
   `os.environ.pop('SDKROOT', None)` on separate lines.
2. Inside `nf`, replace every `simulator` with `device`, including the import
   and assertions. This selects `lower_exports device` and
   `render_exports relocatable device` before evaluation.
3. Replace the `assemble` call with the following, targeting iOS with an empty
   SDK root:

   ```python
   p.run(d, 'assemble', ['/usr/bin/clang', '-target', 'arm64-apple-ios14.0',
       '-v', '-isysroot', str(d / 'empty'), '-c', '-x', 'assembler', 'education.s', '-o', 'education.o'])
   ```

4. In the `LC_BUILD_VERSION` assertion change `platform 7` (simulator) to
   `platform 2` (device). Replace the `_education` assertion with these two
   checks, keeping the `nundefsym 0` and payload checks:

   ```python
   assert re.fullmatch(r'0+ T _education', symbols.strip())
   assert not p.run(d, 'undef', ['/usr/bin/nm', '-u', 'education.o'])
   ```

Two device builds produced the same arm64 `MH_OBJECT` (platform **2**, minimum
iOS 14.0, `sdk n/a`), with only `_education` exported and no undefined symbols.
All 108 bytes of `__TEXT,__text` matched the renderer. Compared with the
simulator object below, only the platform byte differed. Device object SHA-256:
`7748f9c978f7a5739433e46be63e67b0dd3118f043949d4b2c44451ca9ff214a`.

Linking a device app requires an iPhoneOS SDK and a host that calls `education`.
Installing and running it on a compatible device also requires a signed,
appropriately provisioned app. No linking, signing, device connection or
execution was performed.

### Four-condition permit objects (simulator and device)

Use the simulator recipe once per target in fresh directories. For the device
apply its `nf`, clang and platform changes above. For both, use the empty SDK
root as in the device recipe (keep `-simulator` for the simulator). Keep the
recipe's `education.s` and `education.o` filenames. Replace the `source =` line
with the same input order and separators as `test.py --emit-approval-grade`:

```python
names = ('education.rt', 'replay.rt', 'approval.rt', 'approval_grade.rt')
source = '\n'.join(Path(p.__file__).with_name(n).read_text() for n in names).encode()
```

Replace the simulator's single-symbol assertion with these checks for both
targets (use this block instead of the two device symbol checks in step 4):

```python
expected = {'_education', '_replay_matches', '_approval_permit', '_approval_grade_permit'}
assert len(symbols.splitlines()) == len(expected)
assert set(re.findall(r'^[0-9a-fA-F]+ T (\S+)$', symbols, re.M)) == expected
assert not p.run(d, 'undef', ['/usr/bin/nm', '-u', 'education.o'])
```

Replace `code =` to include every export, then keep the section size and byte
comparisons. The first `.byte` alone covers only `_education`.

```python
code = bytes(int(b) for row in re.findall(r'^\.byte ([0-9,]+)$', asm, re.M)
             for b in row.split(','))
```

At `a6a8e30ef` with Apple clang 21, both arm64 objects matched all 344 bytes
of `__TEXT,__text`, with exactly those four exports and no undefined symbols.
Only the platform byte differed (7 simulator, 2 device). This checks object
generation only; neither object was linked or executed.

### Static archives for the four-export iOS objects

Set `DEVICE_OBJ` and `SIMULATOR_OBJ` to the absolute paths of the two validated
`education.o` files above (named `grade.o` in the local check). Keep the
platforms separate: both use arm64. Apple `libtool -static -D` creates a
deterministic archive for each input. Run in a fresh output directory:

```sh
(
  set -eu
  archive() {
    obj=$1
    lib=libgrade-$2.a
    /usr/bin/libtool -static -D -o "$lib" "$obj"
    /usr/bin/libtool -static -D -o "repeat-$lib" "$obj"
    cmp "$lib" "repeat-$lib"
    ar -t "$lib"
    ar -p "$lib" "${obj##*/}" | cmp "$obj" -
    nm -g "$lib"
    otool -hv -l "$lib"
  }
  archive "${DEVICE_OBJ:?}" device
  archive "${SIMULATOR_OBJ:?}" simulator
)
```

Both `cmp` checks passed for each platform: the repeated archive was identical
and the archived object matched its input. Expect one object member besides
the `__.SYMDEF SORTED` index. Require exactly the four `T` symbols listed above
and no undefined symbols in `nm -g`. Check `ARM64` and `OBJECT` in the Mach
header, then `LC_BUILD_VERSION` with `minos 14.0` and platform `IOS` (2) for
the device or `IOSSIMULATOR` (7) for the simulator.

Creating an XCFramework with `xcodebuild -create-xcframework` still requires
full Xcode. Linking and execution remain unverified on both iOS targets.

### Swift entry for the four-export simulator object

Reuse `GradeFixtureChecks.main()` in `education_grade.swift`. It calls
`ApprovalDemo.simulatedPermit(for:gradeSuitable:)` with a synthetic educational
request. After explicit approval, grade `1` permits, missing (`nil`) and
unsuitable (`0`) deny. After retry, the old request denies even with grade `1`.
`CONCURRENT_REPLAY` and `APPROVAL_WEB` exclude the other fixture entry points;
leave `GRADE_WEB` undefined. No web server or CLI classifier is needed.

**Local result at `d5fa7a59d`: iOS Simulator not linked or run.** With
`/Library/Developer/CommandLineTools` selected, the SDK probe reported
`SDK "iphonesimulator" cannot be located` and the separate `simctl` probe
reported `unable to find utility "simctl"`. On macOS arm64, both the existing
`education_grade.py` control and the three Swift sources below linked against
the macOS object, called all four exports and passed 1,311 checks. That result
does not validate the simulator ABI or runtime.

To try the simulator link from the repository root, keep `WORK` set to the
validated **four-export simulator** directory above (platform 7). Use a fresh
absolute output path for the executable and module cache. Probe the SDK and
runtime tool independently: a missing SDK blocks linking; missing `simctl`
blocks execution.

```sh
xcode-select -p
xcrun --sdk iphonesimulator --show-sdk-path
xcrun --find simctl
```

```sh
src=rattle/reference/stage0/macos
out=$(mktemp -d "${TMPDIR%/}/opencode/grade-sim.XXXXXXXX") &&
sdk=$(xcrun --sdk iphonesimulator --show-sdk-path) &&
xcrun --sdk iphonesimulator swiftc -sdk "$sdk" -target arm64-apple-ios14.0-simulator \
  -parse-as-library -DAPPROVAL_WEB -DCONCURRENT_REPLAY -DNATIVE_REPLAY -DNATIVE_APPROVAL \
  -Xcc -DNATIVE_REPLAY -Xcc -DNATIVE_APPROVAL -Xcc -DNATIVE_GRADE \
  -module-cache-path "$out/module-cache" -import-objc-header "$src/education.h" \
  "$src/education_replay.swift" "$src/education_approval.swift" "$src/education_grade.swift" \
  "${WORK:?set WORK to the simulator build}/education.o" -o "$out/grade-checks" &&
otool -hv -l "$out/grade-checks"
```

Check for ARM64 `EXECUTE` and `LC_BUILD_VERSION` platform 7 (iOS Simulator).
For this command-line fixture use `spawn` with the UDID of one already booted,
compatible arm64 iOS simulator from the list, in the same shell:

```sh
xcrun simctl list devices booted
xcrun simctl spawn "${SIM_UDID:?set SIM_UDID to the booted simulator UDID}" "$out/grade-checks"
```

Require exit status zero and `synthetic grade checks=1311 passed` from `spawn`.

### Observed simulator object validation, 2026-12-26

Actual model `openai/gpt-6.1-sol`; initial and final lid checks reported
`AppleClamshellState = No`. With native AnTT and Apple clang 21.0.0,
the retained earlier probe and an
independent fresh run of this recipe produced an arm64 `MH_OBJECT`,
`LC_BUILD_VERSION` platform **7 (iOS Simulator)**, minimum OS 14.0, `sdk n/a`,
one globally defined `_education`, and zero undefined symbols. All 108 bytes of
`__TEXT,__text` matched the renderer's `.byte` payload. Object SHA-256:
`73916de399a572780c7d6a389989ea0c6d44b241117309d1d9b6f5019bea8820`.
These checks distinguish a simulator object from a macOS or iOS-device object;
architecture alone cannot do that. The hash is a local toolchain observation,
not a portable reproducibility guarantee.

**Neither linked nor run:** this object has no executable entry point or app
bundle. Linking a simulator host requires an installed, selected Xcode with a
compatible iPhoneSimulator SDK and its libraries/frameworks, an arm64 simulator
target, and a host that calls the C-compatible `education` export. Running that
host requires `xcrun simctl` from Xcode, an installed compatible iOS Simulator
runtime and an available/booted simulator device (plus a valid simulator app
bundle for an app launch). Command Line Tools alone and a macOS SDK do not
establish these prerequisites. No SDK link, simulator launch, real-device
connection, or toolchain installation was performed for this object check.

## Runnable offline video-text CLI (macOS arm64)

At baseline `c7217a713ac46c08745c7bb09316d0a19e80f9f1`, the targeted survey
found the native Swift/C bridge and serial/concurrent `Replay` correlation above,
but no text classifier or runnable title/description entry point in this directory.
`education_cli.swift` adds a replaceable `TextClassifier` interface and reuses
`Replay.play` / `Replay.receive`, the unchanged C header and the retained Rattle
export. Every reported decision comes from native `education(7, purpose)`;
Swift only classifies, validates inputs, correlates results and formats JSON.

Build with the existing Apple tools and previously validated assembly (no Rattle
regeneration or AnTT/proof run). Use a new output directory under an authorized
scratch parent, with the MacBook lid open:

```sh
src=rattle/reference/stage0/macos
/usr/bin/python3 -I -B "$src/education_cli.py" "$ASSEMBLY" "$SCRATCH/text-cli"
"$SCRATCH/text-cli/education-swift" --title 'Synthetic algebra lesson' \
  --description 'Worked example: solve 2x + 3 = 7.'
```

The executable accepts `--title TEXT --description TEXT` and optional
`--classification FILE.json`; `--help` prints usage. JSON `decision` is `allow`
(放行), `deny` (禁止) or `pending` (待分类), with native policy result 0, 1 or 3.
All three are successful CLI invocations (exit 0). Input/technical errors emit
an `error` JSON object to stderr and exit 2, without a decision on stdout.

The default **offline-synthetic-exact-rules-v1** is deliberately only two exact
title/description fixtures: the algebra pair above is educational, and title
`Synthetic dance clip` with description `Entertainment-only dance montage.`
is noneducational. Every other pair remains pending, including empty descriptions
and near matches. This is an end-to-end baseline, not general video understanding.
Title must be nonblank; an empty description is valid but insufficient evidence.

External classifiers can supply a UTF-8 JSON file, for example:

```json
{
  "title": "Synthetic unknown",
  "description": "No evidence.",
  "purpose": "educational",
  "evidence": "Synthetic caller assertion."
}
```

Pass it with `--title 'Synthetic unknown' --description 'No evidence.'
--classification /path/to/result.json`. Title and description must exactly match
the current input; purpose must be `educational`, `noneducational` or `pending`.
Missing/null/blank evidence retains pending; malformed files, mismatches and
unsupported labels are errors. Evidence is an **unverified caller assertion**,
not independent verification of a classifier's accuracy. Accepted classifications
go through existing Replay token/session/first-result validation before Rattle.
This synchronous CLI creates one process-local playback; it does not import
arbitrary external replay tokens or implement a cross-process callback protocol.

`classification_latency_ms` measures the monotonic local classify call, excluding
build/startup/policy/formatting. External mode includes file reading and decoding,
**not** the external model's earlier inference time. `input_tokens` and
`output_tokens` are always JSON `null`: no tokenizer or API usage was collected.

### Actual synthetic acceptance, 2026-12-26

Actual configured model `openai/gpt-6.1-sol`; initial AppleClamshellState `No`.
The build reused the existing assembly SHA-256
`6e38420d8ea2c7687d637ed7a4fbfa9bd103567e4e8477d37d91a81362a6598b`.
The existing driver verified arm64 Mach-O, defined `_education`, a direct
`bl _education` instruction and unchanged input/executable hashes. Three built-in
synthetic checks passed. Host SHA-256:
`fa9bfa5c61d2a342f59ab8e5ed3b0c9342fb67daceed222125c01ecd2e863475`.

`education_cli_test.py CLI_BINARY NEW_OUTPUT_DIRECTORY` then passed 15 actual
process cases: offline allow/deny/unknown; external allow/deny/pending/missing and
blank evidence; mismatched/unsupported/malformed/missing external files; missing,
blank and duplicate options. Successful cases checked nonnegative latency, null
token counts and native policy call counts (one pending, two completed).

One directly usable command on the validation machine is:

```sh
/var/folders/7r/z_ly3lz52yb0y4cl3drmxsdr0000gn/T/opencode/text-cli-d5a07-run1/education-swift \
  --title 'Synthetic algebra lesson' --description 'Worked example: solve 2x + 3 = 7.'
```

Build products, input fixtures, logs and evidence remain in authorized local
scratch storage (`text-cli-d5a07-run1` and `text-cli-d5a07-acceptance`). No model
network call, component installation, real device connection or proof was run.

## Synthetic teacher approval and simulated playback permit

Baseline: `835409770a43cba235da58be0d50c6ba8130943e`. A targeted review
found the existing text CLI, serial/concurrent Replay and native full-width
request matcher, but no teacher approval fixture in this directory.
`education_approval.swift` reuses `OfflineSyntheticRules`, `Replay`,
`Request.matches` and the existing native exports. `APPROVAL_DEMO` only selects
the alternate executable entry point in `education_cli.swift`.

Run the local, synthetic event workflow with existing Apple tools and a retained
validated dual-export assembly (`education` and `replay_matches`):

```sh
src=rattle/reference/stage0/macos
/usr/bin/python3 -I -B "$src/education_approval.py" "$ASSEMBLY" "$SCRATCH/approval"
"$SCRATCH/approval/native/education-swift" --synthetic-demo
```

The Python entry builds a Swift-matching control and a native-Rattle-matching
host, runs the same 26 assertions and six JSON event snapshots on each, and
requires their complete outputs to be identical. It refuses existing output
directories and retains build logs, assembly/object/executable hashes, linked
symbols, disassembly, host results and `comparison.json`. The native host must
contain direct calls to both `_education` and `_replay_matches`.

The **simulated** permit gate requires all of:

* A request matching the current session, request number and video.
* A completed classification whose unchanged native policy result is exactly 0.
* An explicit approve decision from the trusted synthetic teacher fixture for
  this current request. The first teacher decision wins.

Classification results are suggestions, including when the underlying policy
returns 0. They do not themselves create a simulated permit. Teacher rejection,
awaiting approval, pending classification, stale approval after a switch or
retry, wrong video, and mismatched full-width request IDs cannot produce a
permit. Returning to the same video creates a new session. Native deny (1),
preserve (2), and unsupported (4) remain non-permitting even with teacher
approval. Both `play` and `retry` clear the teacher decision. Approval before
classification is supported but remains non-permitting until classification
completes with native allow.

Teacher identity is **simulated by construction in a trusted test fixture**;
there is no production authentication or caller-facing teacher-event protocol.
The executable accepts only `--synthetic-demo`, not arbitrary approval JSON.
Snapshots explicitly report `production_authentication: false` and
`real_playback: false`. A permit is an inert process-local test value, not a
credential, device capability, playback action, or reusable external token;
the gate is queried again against current state for each simulated request.
The existing text CLI's `decision: allow` remains a native classification-policy
result, not a teacher-approved playback permit. This demo adds no real player.

### Actual focused validation, 2026-12-26

Configured model `openai/gpt-6.1-sol`; initial measured AppleClamshellState `No`.
The retained assembly was
`$SCRATCH/replay-compose.B3tQlZeX/check2/replay/generated.s`, SHA-256
`005e6f344e7e1b4e60be75c80fa22c03142158b7f89f3d7fbf85fa37478f277c`.
Here `$SCRATCH` is the authorized local directory
`/var/folders/7r/z_ly3lz52yb0y4cl3drmxsdr0000gn/T/opencode`.

* `education-approval-1d183-run1`: both approval hosts passed 26 checks each,
  with identical event snapshots and results; `comparison.json` retained.
* `education-approval-1d183-replay`: existing `education_replay.py --native-match`
  passed all 23 native replay checks using the same assembly.
* `education-approval-1d183-cli`: existing CLI built and passed its three
  synthetic checks; `education-approval-1d183-cli-tests` passed all 15 existing
  process cases via `education_cli_test.py`.

The native approval executable is directly runnable:

```sh
/var/folders/7r/z_ly3lz52yb0y4cl3drmxsdr0000gn/T/opencode/education-approval-1d183-run1/native/education-swift --synthetic-demo
```

Native approval executable SHA-256:
`e8ea420144e9d9394ddfe996b40a069dcc8649a7281d804c508e2606f783eeb2`.
This validation used synthetic text/events, existing tools, and retained assembly;
it performed no model/API calls, installs, real-data/device/video operations,
compiler rebuild, proof run, or cryptanalysis. Local build products and existing
untracked workspace evidence are retained.

### Checking the permit gate on the actual MIR

```sh
src=rattle/reference/stage0/macos
/usr/bin/python3 -I -B "$src/test.py" "$ANTT" "$SCRATCH/gate-emit" --emit-approval
/usr/bin/python3 -I -B "$src/test.py" "$ANTT" "$SCRATCH/gate-mir" --check-approval-mir
gate="$SCRATCH/gate-mir/approval"
cmp "$SCRATCH/gate-emit/approval/main.rt" "$gate/main.rt"
cmp "$SCRATCH/gate-emit/approval/generated.s" "$gate/generated.s"
shasum -a 256 "$gate/Lower.out" "$gate/generated.s"
```

The check uses the same three files as `--emit-approval`. As for replay, the
driver inserts the complete accepted `lower_exports mac` normal form from
`Lower.out` into [ApprovalMir.antt.in](ApprovalMir.antt.in). `exports` checks
the table (`education` 38, `replay_matches` 39, `approval_permit` 40). Both
`render_exports` and the proof use that same `mir`. The generated assembly
exports `_approval_permit` and matched the ordinary build byte for byte.

For all three arguments below 256, `correct` proves that `Darwin.pure_run`
on entry 40 returns the `u8` specified by `permit`. `permit_iff` and
`deny_otherwise` prove that the byte is 1 exactly for `(1, 1, 1)` and 0 in
every other case. `ApprovalMir.log` records `antt check --no-cache` (8
declarations admitted, 0 rejected, 0 with holes; native `nat`, `char`,
`string`). Only the gate is proved. The proof starts at MIR and excludes
source lowering and reinsertion, approval authenticity, video comparison,
host argument construction, Swift, FFI and ARM64 machine code.

### Native Rattle permit gate (follow-up)

Baseline: `3046fd12f9af6850270a77e9ec1ed210422a88b8`.
[approval.rt](approval.rt) adds the minimal pure export
`approval_permit(approved, current_match, policy_allowed) -> u8`. Each input is
an established-condition byte: **only 1 means true**, 0 means absent/false,
and 2–255 mean unknown. The result is 1 only for `(1, 1, 1)` and 0 otherwise.
`policy_allowed` is a normalized condition, **not** the raw `education` result:
the host sends 1 only for a completed native policy result of 0. In particular,
raw policy deny 1 never becomes a true allowed condition.

`test.py --emit-approval` concatenates the existing `education.rt`, `replay.rt`
and new `approval.rt`, then uses the existing pinned Stage 0 `lower_exports`
path. There is no backend extension. `--native-permit` selects the Rattle permit
gate in the native approval host while the Swift control keeps the baseline
Swift predicate. All three functions use the existing C/Swift arm64 bridge.

Reproduce with the already-built local AnTT executable and existing Apple tools:

```sh
src=rattle/reference/stage0/macos
/usr/bin/python3 -I -B "$src/test.py" "$ANTT" "$SCRATCH/approval-emit" --emit-approval
/usr/bin/python3 -I -B "$src/education_approval.py" --native-permit \
  "$SCRATCH/approval-emit/approval/generated.s" "$SCRATCH/approval-host"
"$SCRATCH/approval-host/native/education-swift" --synthetic-demo
"$SCRATCH/approval-host/native/education-swift" --gate-checks
```

The new export is only the final conjunction. Its host assumptions are explicit:

* `trustedFixtureTeacher` still admits only a current request and its first
  fixture decision; video text is matched in the host alongside native
  full-width session/request matching. No caller assertion establishes identity.
* Host state remains serial, privately mutated through the existing replay and
  approval methods. `play` and `retry` still clear teacher decisions, and stale,
  wrong-video and duplicate/conflicting teacher events remain rejected.
* Only the fixture's `.approve` maps to `approved = 1`; absence and `.reject`
  map to 0. Only `Request.matches` maps to `current_match = 1`.
* The host maps completed native allow to `policy_allowed = 1`; incomplete,
  missing, deny, preserve and unsupported states map to 0. Absent playback sends
  three absent conditions and returns no permit. The existing purpose policy
  itself is unchanged and cannot be overridden by approval.

The pure function cannot authenticate a teacher, validate string identity,
establish classification truth, manage state or prevent a dishonest host from
asserting false input flags. Those remain trusted host/fixture assumptions.
The permit remains an inert synthetic test value; no real playback or
production authentication has been added.

Actual validation on 2026-12-26 used configured model `openai/gpt-6.1-sol` and
initial measured AppleClamshellState `No`. The working-tree skill was absent,
but `git cat-file -e HEAD:skills/rattle/SKILL.md` found it in the fixed baseline;
the skill and language guide were read through `git show` before editing Rattle.
The existing AnTT executable was
`$SCRATCH/antt-20261221.aznwb5/antt/target/aarch64-apple-darwin/debug/antt`.
Only `antt nf` evaluation/compilation was run, with no proof/check command.

Retained evidence under the authorized `$SCRATCH` directory defined above:

* `approval-native-4dfb-emit`: successful Stage 0 export, source snapshot and
  compiler logs. Assembly SHA-256
  `5672642fe32209e689936e12de209e2cb4211010206c28b742e3b724b745b518`.
* `approval-native-4dfb-host`: original 26 assertions and six snapshots passed
  on each host, with identical outputs recorded in `comparison.json`.
  `native/gate-results.out` records 771 additional passing checks: all eight
  boolean triples, each unknown byte 2–255 in each position with the other two
  conditions true (762 cases), and absent host playback (one case).
* `approval-native-4dfb-host/native`: arm64 Mach-O, definitions and direct
  `bl` calls to `_education`, `_replay_matches` and `_approval_permit` verified;
  executable SHA-256
  `bb4ead94389fd721a67c2501006f57ca16005feec66182912abf0d64d3869c22`.
* `approval-native-4dfb-replay`: all 23 existing native-match replay checks
  passed with the newly emitted assembly, including stale tokens, bit 63,
  repeated results, pending, policy deny, preserve and unsupported inputs.

Direct local entry:

```sh
/var/folders/7r/z_ly3lz52yb0y4cl3drmxsdr0000gn/T/opencode/approval-native-4dfb-host/native/education-swift --synthetic-demo
```

Compilation succeeded without a new limitation. No proof, backend expansion,
component installation, real device/video/data, model/API call or cryptanalysis
was involved; existing untracked workspace evidence and local outputs remain.

### Optional independent grade-fit composition

[education_grade.md](education_grade.md) documents the opt-in four-condition
synthetic native gate, its Swift composition, reproduction and ARM64 acceptance.
The ordinary three-condition export and existing preview keep their behavior.

For the four sources at `36ee176871cff0fea1ef4c168ae6be338e51961a`, use the
same `src`, `ANTT` and `SCRATCH` as in that document and fresh output paths:

```sh
/usr/bin/python3 -I -B "$src/test.py" "$ANTT" "$SCRATCH/grade-build" --emit-approval-grade
/usr/bin/python3 -I -B "$src/test.py" "$ANTT" "$SCRATCH/grade-proof" --check-approval-grade-mir
gate="$SCRATCH/grade-proof/approval_grade"
cmp "$SCRATCH/grade-build/approval_grade/main.rt" "$gate/main.rt"
cmp "$SCRATCH/grade-build/approval_grade/generated.s" "$gate/generated.s"
shasum -a 256 "$gate/Lower.out"
```

[ApprovalGradeMir.antt.in](ApprovalGradeMir.antt.in) uses the complete accepted
`lower_exports mac` result for both rendering and `Darwin.pure_run`. `exports`
checks the table including `approval_grade_permit` (41). Unlike the separate
`--check-approval-mir` check of entry 40, `correct` starts at 41 and follows
its call to 40 when grade suitability is 1. Together with `permit_iff` and
`deny_otherwise`, it establishes for arbitrary `u8` inputs that the result is
1 exactly when approval, current match, policy allow and grade suitability are
all 1, and 0 otherwise. `ApprovalGradeMir.log` recorded 8 declarations admitted,
0 rejected, 0 with holes (`antt check --no-cache`). Both comparisons matched;
`Lower.out` SHA-256 was `10772c90cd5580c8274681754d97cec2e09ceaf3a0eb96dcaadaea406941dd5c`.

The host remains responsible for authenticating and associating all four inputs
with the request. This pure MIR result excludes source lowering and reinsertion,
Swift, FFI, devices and machine code.

### Quick C smoke test for the four macOS exports

From the repository root on Apple silicon, point `grade` at the output directory
from the `start-grade` example above, and `out` at a fresh writable directory.
That command retains the grade-enabled export at
`$grade/emit/approval_grade/generated.s`; use it to assemble the Rattle exports
and link the C host with the **same macOS 13.0 deployment target**. The target
recorded in the final executable does not lower an input object's minimum OS.
This example uses [education.h](education.h):

```sh
src=rattle/reference/stage0/macos
grade=/path/to/scratch/grade-demo-1
asm="$grade/emit/approval_grade/generated.s"
out=/path/to/scratch
/usr/bin/clang -arch arm64 -target arm64-apple-macos13.0 \
    -mmacosx-version-min=13.0 -c "$asm" -o "$out/education.o" &&
/usr/bin/clang -std=c11 -Wall -Wextra -Werror -target arm64-apple-macos13.0 \
    -mmacosx-version-min=13.0 \
    "$src/education_smoke.c" "$out/education.o" -o "$out/education_smoke" &&
    /usr/bin/xcrun vtool -show-build "$out/education.o" "$out/education_smoke" &&
    "$out/education_smoke"
```

If starting from an existing `education.o` built with another deployment
target, use the retained generated assembly for that same export as `asm` and
reassemble it first. For a SwiftPM build, `--macos-deployment-target 13.0` sets
the package manifests; the explicit clang target below sets it for this object
and C host as well:

```sh
/usr/bin/clang -arch arm64 -target arm64-apple-macos13.0 \
    -mmacosx-version-min=13.0 -c "$asm" -o "$out/education.o"
/usr/bin/clang -std=c11 -Wall -Wextra -Werror -target arm64-apple-macos13.0 \
    -mmacosx-version-min=13.0 "$src/education_smoke.c" "$out/education.o" \
    -o "$out/education_smoke"
```

Check that both the object and executable report `minos 13.0` with
`xcrun vtool -show-build`; linking an object with a higher minimum can produce
a deployment-target mismatch warning even when the final executable is marked
13.0.

[education_smoke.c](education_smoke.c) prints `education smoke: PASS` and exits
0 after 11 fixed checks. The first mismatch prints the call and both values to
stderr and exits 1. `education` returns 0 for allow; both permit gates require
exactly 1 for each flag, rejecting bytes such as 2 and 255. `replay_matches`
must detect a difference in bit 63 of either identifier. No exhaustive sweep
is run. The example ran on macOS 26.7.3; the 13.0 deployment target does not
establish that it ran on macOS 13.

### Compare two offline approval-grade builds

Run from a clean repository root at `f32ce54d9f7480af6eeeba050e742a72b5ceb73d`
with the pinned Git objects already local. Set `ANTT` to the existing arm64
executable and `SCRATCH` to a writable directory outside the checkout. The loop
builds twice in sequence, with fresh outputs and separate Swift module caches.
It links the grade-enabled [web host](education_web.py) directly without
starting a server.

```sh
(
  set -eu
  src=rattle/reference/stage0/macos
  root=$(mktemp -d "${SCRATCH:?}/approval-repro.XXXXXX")
  for run in first second; do
    out="$root/$run"
    /usr/bin/python3 -I -B "$src/test.py" "$ANTT" "$out" --emit-approval-grade
    /usr/bin/clang -arch arm64 -c "$out/approval_grade/generated.s" -o "$out/education.o"
    /usr/bin/nm -gUj "$out/education.o"
    /usr/bin/xcrun swiftc -parse-as-library -DAPPROVAL_DEMO -DCONCURRENT_REPLAY \
      -DAPPROVAL_WEB -DNATIVE_REPLAY -Xcc -DNATIVE_REPLAY \
      -DNATIVE_APPROVAL -Xcc -DNATIVE_APPROVAL -DGRADE_WEB \
      -DNATIVE_GRADE -Xcc -DNATIVE_GRADE -module-cache-path "$out/module-cache" \
      -import-objc-header "$src/education.h" "$src/education_web.swift" \
      "$src/education_cli.swift" "$src/education_replay.swift" \
      "$src/education_approval.swift" "$src/education_grade.swift" \
      "$out/education.o" -o "$out/education-swift"
  done
  for file in approval_grade/generated.s education.o education-swift; do
    shasum -a 256 "$root/first/$file" "$root/second/$file"
    cmp "$root/first/$file" "$root/second/$file"
  done
)
```

All three pairs had matching SHA-256 digests. Both objects defined exactly four
external symbols: `_education`, `_replay_matches`, `_approval_permit` and
`_approval_grade_permit`. This result is limited to identical sources and inputs
on the same Mac with the same arm64 AnTT binary and Apple Swift 6.4. It does not
establish reproducibility across machines or toolchain versions, or for rebuilding
AnTT itself.

A separate check at `be8b188296c8299c4c7ae71c94fe829c7f412b01` used two
independent checkouts at different absolute paths and a third isolated checkout
with spaces in both the source and output paths. Across all three builds, the
generated assembly, object file and web host executable each had a consistent
SHA-256 digest. The web host passed its readiness probe in all three builds. This
result applies only to the Mac tested with its local arm64 AnTT binary and
Apple Swift 6.4.

These checks have distinct scopes:

* The `education_web.py build` host's `--self-test`, including builds with
  `--grade-gate`, prints `native web host ready` and exits zero. This is a
  readiness probe, not an approval or grade behavior matrix.
* The standalone `education_grade.py APPROVAL_GRADE_ASSEMBLY NEW_OUTPUT`
  builds a separate native fixture. Its successful output is
  `synthetic grade checks=1311 passed`; the retained executable is
  `NEW_OUTPUT/education-swift`. These synthetic grade checks are independent
  of the web host readiness probe and do not exercise HTTP.
* HTTP behavior is checked separately by `education_web_test.py` and the
  opt-in `education_grade_web_test.py`, using the HTTP → serial Swift → native
  Rattle path described below and in [education_grade.md](education_grade.md).
  A readiness message alone does not establish those HTTP results.

### Loopback synthetic approval page

Baseline: `50685052da4fdbc6aae7aaf44fe2b70d1643d35f`.
[education_web.py](education_web.py) adds a minimal Python-standard-library
HTTP page at `127.0.0.1` only. Its persistent serial
[Swift host](education_web.swift) reuses `OfflineSyntheticRules` from the text
CLI, `Replay`, and `ApprovalDemo`; it requires `NATIVE_REPLAY` and
`NATIVE_APPROVAL`. The existing assembly is assembled unchanged. The build
runner verifies arm64 format, definitions and direct calls for `education`,
`replay_matches`, and `approval_permit`. There is no JavaScript/Python permit
predicate or Swift fallback in this page build.

The page selects one of two exact synthetic samples, submits a fresh request,
generates an offline suggestion, and supplies an explicit synthetic teacher
approve/reject fixture event. It displays current request/session, pending or
classified state, native policy result, approval result, evidence and simulated
permit. The target selector retains old request IDs so stale suggestions,
approvals and permit checks can be reproduced. Switching requests clears the
decision; first decision wins. Only a completed policy allow plus a matching
current request and explicit approval produces the inert permit through the
existing native gate. Approval cannot override a native policy deny.

Build using a previously validated `--emit-approval` assembly and a fresh
output directory under the authorized scratch directory (`$SCRATCH` above):

```sh
src=rattle/reference/stage0/macos
ASSEMBLY="$SCRATCH/approval-native-4dfb-emit/approval/generated.s"
WEB_OUT="$SCRATCH/education-web-50685052-build"
/usr/bin/python3 -I -B "$src/education_web.py" build "$ASSEMBLY" "$WEB_OUT"
/usr/bin/python3 -I -B "$src/education_web_test.py" "$WEB_OUT/education-swift"
/usr/bin/python3 -I -B "$src/education_web.py" serve "$WEB_OUT/education-swift" --port 8765
```

Open `http://127.0.0.1:8765/`. Ctrl-C closes the listener and the child host.
`--port 0` selects an ephemeral port and prints its actual local URL. Every
restart creates a fresh in-memory fixture session. The demo shares one serial
state across tabs and limits a session to 128 requests. There is no persistence,
request-path logging, external script, account, API, device or real playback.
Host and Origin checks reject nonlocal browser requests; events require bounded
JSON input. These checks do not establish teacher identity: approve/reject
buttons are explicitly synthetic trusted-fixture events, not authentication.

For a background preview, a shell without job control can start Python with
`SIGINT` ignored. Save the Python PID in the same shell and use `SIGTERM`
when finished. Closing Python's pipes lets the idle Swift host read EOF.

```sh
/usr/bin/python3 -I -B "$src/education_web.py" serve "$WEB_OUT/education-swift" --port 0 &
preview_pid=$!
# After using the printed URL, stop this preview in the same shell:
kill -TERM "$preview_pid"
wait "$preview_pid"  # Status 143 is expected for SIGTERM in sh and zsh on macOS.
```

Validation on 2026-12-26 used configured model `openai/gpt-6.1-sol`, initial
AppleClamshellState `No`, existing Apple compiler tools and Python. No compiler
source build, proof command, installation or cryptanalysis was run. The reused
assembly SHA-256 is
`5672642fe32209e689936e12de209e2cb4211010206c28b742e3b724b745b518`.
The real HTTP → serial Swift → native Rattle test passed 36 assertions covering
pending/no approval, matching approval, rejection, first decision, stale events
even while the current request is permitted, policy deny, malformed/nonlocal
requests and released listener after shutdown. The original approval comparison
also passed 26 assertions on each host with identical results and all 771 native
gate checks. Build evidence and regression outputs stay under `$SCRATCH` in
`education-web-50685052-build` and `education-web-50685052-regression`.
No browser tool was available in this worker session; rendered browser clicks
were not checked. The page route and its real event endpoint were checked over
HTTP, not with a mocked permit implementation.

### Optional silent synthetic video acceptance

Baseline: `0e279856eba03eb05d1f57e26376421546579cad`.
The page can now opt in to a **local, original, silent test-pattern MP4**;
without `--synthetic-media` it continues to produce only inert permit values.
The MP4 is generated by [education_synthetic_video.swift](education_synthetic_video.swift)
using the existing Apple AVFoundation/CoreVideo frameworks: a moving colored
square over a gradient, 320×180, 288 frames at 24 fps (12 seconds), one H.264
video track and **zero audio tracks**. No recording, downloaded media, text
speech, music, account, external service or device is involved.

Use an independent checkout under authorized `$SCRATCH` and a different
loopback port to leave an existing preview and its state intact. From that
checkout, with a fresh build output path:

```sh
src=rattle/reference/stage0/macos
MEDIA_OUT="$SCRATCH/education-media-dfb29-build"
MEDIA_MP4="$SCRATCH/education-media-dfb29-silent.mp4"
/usr/bin/xcrun swiftc -parse-as-library "$src/education_synthetic_video.swift" \
  -o "$SCRATCH/education-media-dfb29-generator"
"$SCRATCH/education-media-dfb29-generator" "$MEDIA_MP4"
/usr/bin/python3 -I -B "$src/education_web.py" build \
  "$SCRATCH/approval-native-4dfb-emit/approval/generated.s" "$MEDIA_OUT"
/usr/bin/python3 -I -B "$src/education_web_test.py" \
  "$MEDIA_OUT/education-swift" "$MEDIA_MP4"
/usr/bin/python3 -I -B "$src/education_web.py" serve \
  "$MEDIA_OUT/education-swift" --port 8766 --synthetic-media "$MEDIA_MP4"
```

The page starts with `preload="none"` and no media URL. Only the current native
permit allows the page to set `/media/REQUEST` and call `video.play()`; the
server independently rechecks that same request through `ApprovalDemo` and
native `approval_permit` on **every media GET**. Missing, old, denied and revoked
permits return 403 without MP4 bytes. The optional MP4 is one fixed generated
fixture for all synthetic samples, not a video selected from user text.

Switching a request or revoking approval pauses the element immediately and
clears its source before awaiting the event response. Revocation is final for
that request: host state maps it to rejection and the existing native gate
returns no permit. No Rattle source or approval-gate semantics changed.
Chromium testing found that removing `src` and calling `load()` could retain
the old `currentSrc`; replacing the cleared element also resets that observable
state, time, buffer and decoder. While a source is present the page polls the
serial host every 500 ms; page exit and event failures also clear the element.

Actual acceptance used an independent scratch checkout and Orca-managed,
keep-open terminal on `127.0.0.1:8766`, leaving the original `8765` process,
checkout and page state untouched. The configured model was
`openai/gpt-6.1-sol`, initial measured AppleClamshellState was `No`, and no
installation, proof command or cryptanalysis was run. In a new isolated Orca
browser profile, actual button clicks and DOM observations confirmed:

* Before approval, both initially and after the educational suggestion:
  no source, `readyState=0`, zero media resource requests and `media_reads=0`.
* After current approval: `paused=false`, `readyState=4`, time advanced from
  `0.1904` to `0.5913` seconds, and 15 video frames were decoded.
* After switching: `approval=none`, no permit, `paused=true`, `currentSrc=""`,
  time 0, `readyState=0`, and zero buffered ranges.
* A second approved request played (time `0.2668` → `0.5689`, 15 frames), then
  the revoke button produced `approval=revoked`, no permit, and the same fully
  cleared media state. Attempting approval again was rejected.

The real HTTP/Swift/native test passed 46 checks with the generated MP4,
including media denial before approval, stale media URLs, successful permitted
MP4 delivery, irreversible revocation and released test listener. Original
Swift/native approval comparisons remained identical (26 checks each), and all
771 native gate checks passed. Generated media, executables, object files and
build logs remain under `$SCRATCH` and are not committed.

This is a cooperative local synthetic demonstration, not production identity
verification or DRM. It cannot retract bytes already delivered to a browser;
the controlled page stops and discards its own element, and subsequent media
GETs are denied. Cross-tab changes are noticed by polling rather than an atomic
media-server/browser transaction. Only the existing Orca Chromium browser was
tested; no claim is made about other browsers or external playback systems.
Stop the independent preview with Ctrl-C in its Orca terminal, which closes its
listener and native child without affecting the original preview.

### Local service restart acceptance

Baseline: `d2b2a0b2b890323bf8d98dde1e3f3cdb7250e055`.
Restart testing used another independent checkout under authorized `$SCRATCH`,
the already validated native `education-swift` binary and original silent MP4,
an isolated Orca browser profile, and an Orca-managed terminal on
`127.0.0.1:8767`. The existing `8765` and `8766` servers, files and page states
were left intact. Configured model: `openai/gpt-6.1-sol`; initial measured
AppleClamshellState: `No`.

Actual restart reproduction found a client-only state-display problem: after
a connection failure the player was cleared, but the old approved/permit
display remained, and removing the media source also stopped the poll that
would have noticed the new server. The minimal correction invalidates that
display as **offline/unconfirmed**, clears old request options and keeps
retrying the state query every 500 ms while disconnected. A successful response
with no current request clears the request selector. No server persistence,
Swift state, native Rattle gate or media-permit predicate changed.

The corrected page was loaded once before acceptance; it was **not reloaded**
between stopping and starting the tested service. Normal submit, suggestion
and approve button clicks produced playback (time `0.1975` → `0.4986` seconds,
10 decoded frames). Ctrl-C stopped Python PID 65791 and native child PID
65805; process inspection confirmed both exited. After 1.2 seconds down, the
old player reference was paused and the current element had empty source,
time 0, `readyState=0`, no buffered ranges and no displayed permit; the page
showed `offline/unconfirmed` and no old target options.

Starting the same command on the same port created Python PID 65992 and a new
native child PID 66006. Without a page reload, retry polling observed
`status=idle`, `approval=none`, `request=null`, no permit and zero media reads;
the player remained cleared. Submitting a new request and generating its
educational suggestion still produced no source, no media read and no permit.
Only a new explicit approve click started playback (time `0.1802` → `0.4842`,
10 decoded frames, `paused=false`, `readyState=4`); the old element remained
paused. Process-local request numbers may start at 1 again: the tested reset
is empty in-memory host state, not durable global request identity.
The existing 46-check real HTTP/Swift/native media regression also passed;
its separate ephemeral listener was released after the test.

To reproduce from the independent checkout using the retained fixtures:

```sh
/usr/bin/python3 -I -B rattle/reference/stage0/macos/education_web.py serve \
  "$SCRATCH/education-media-dfb29-build/education-swift" --port 8767 \
  --synthetic-media "$SCRATCH/education-media-dfb29-silent.mp4"
```

Open `http://127.0.0.1:8767/`, submit, suggest and approve. While playing,
stop with Ctrl-C, leave the service down for more than one poll interval, then
run the same command again without reloading the page. Check the reset and
repeat submit/suggest/approve. Ctrl-C in this independent terminal stops only
the test service and releases its native child and port. The retained preview
is a managed keep-open terminal, not an unmanaged background process.

This verifies a local macOS Python/Swift **service-process restart** and Orca
Chromium client recovery, not an iPad reboot, OS reboot, browser restart or
real-device behavior. Polling is cooperative, not an atomic media revocation
protocol, and cannot recall bytes already delivered. No installation, new
media, account, external API, device, proof or cryptanalysis was used.

### Independent local approval queue

Baseline: `cf19b15610652f5695516c00866a6d58f6c6786b`.
The web host now retains a bounded in-memory queue (128 synthetic entries).
Each entry owns a value copy of the existing `ApprovalDemo`/`Replay` state,
its fixed sample, suggestion evidence and teacher decision. One allocator
issues distinct process-local session/request tokens before each copy is
created. Suggesting, approving, rejecting or revoking one entry does not mutate
another entry. Existing first-decision, native policy and final-revocation rules
apply independently to every entry.

**Selection and approval are separate.** The queue has one shared selected
entry; only that entry can obtain a permit. Selection is an additional trusted
host condition, followed by the original `simulatedPermit` path through native
Rattle matching and `approval_permit`. The HTTP media route already rechecks
that result on each GET. An approved unselected entry has no permit and its
media URL returns 403. Selecting it again can recover a permit from its retained
approval; a rejected entry remains rejected. These queue semantics supersede
the historical single-request web behavior where switching discarded the
previous request's approval. The underlying `ApprovalDemo` and Rattle sources
are unchanged.

The existing dropdown now selects an entry through an explicit host event.
A small text list and dropdown labels show all entries' pending/classified and
approval states; the existing detail section shows the selected entry. Selection
clears the old player before awaiting the host result. The list is rebuilt only
when queue state changes, preserving dropdown options during ordinary playback
polls. Existing offline cleanup/reconnection behavior is retained. The queue is
serial, local and shared across tabs, not a multi-user authentication system;
it is lost on service restart and has no persistent storage or delete workflow.

Validation used an independent authorized scratch checkout and an Orca-managed
keep-open terminal on `127.0.0.1:8768`, preserving the existing `8765`, `8766`
and `8767` files, processes and page states. Configured model:
`openai/gpt-6.1-sol`; initial and pre-commit AppleClamshellState: `No`. Existing
Apple/Python tools, validated native assembly and the existing original silent
test-pattern MP4 were reused, without installation, proof commands, real data,
accounts, external APIs, devices or cryptanalysis.

Actual normal clicks in a new isolated Orca browser profile confirmed:

* Two pending entries were visible simultaneously; approving selected A left
  B pending. A played (`0.2002` → `0.9017` seconds, 21 decoded frames), and the
  dropdown option node remained stable across the playback poll.
* Selecting B paused the old A player and cleared source, time, ready state and
  buffered ranges. A retained `approved` but had no permit while unselected.
* Suggesting and explicitly rejecting B left A approved; both were educational
  policy allows, so the different result came from independent teacher events.
* Selecting A again played (`0.2153` → `0.5165`, 15 frames) while B remained
  rejected and unpermitted. Both states were visible in the queue list.

The real HTTP → Swift → native Rattle test passed 67 checks with media (65
without media), including four distinct tokens, retained independent decisions,
selection-bound permits/media, policy deny, first decision, revocation of an
unselected entry without affecting the selected one, and released ephemeral
test listener. Build validation checked arm64 definitions and direct calls to
`education`, `replay_matches` and `approval_permit`. This is local Chromium and
synthetic media acceptance only, with the same cooperative-polling and
already-delivered-byte limitations described above.

From the independent checkout, use a fresh output directory to build and run:

```sh
src=rattle/reference/stage0/macos
QUEUE_OUT="$SCRATCH/education-queue-50cbc4-build"
/usr/bin/python3 -I -B "$src/education_web.py" build \
  "$SCRATCH/approval-native-4dfb-emit/approval/generated.s" "$QUEUE_OUT"
/usr/bin/python3 -I -B "$src/education_web_test.py" "$QUEUE_OUT/education-swift" \
  "$SCRATCH/education-media-dfb29-silent.mp4"
/usr/bin/python3 -I -B "$src/education_web.py" serve "$QUEUE_OUT/education-swift" \
  --port 8768 --synthetic-media "$SCRATCH/education-media-dfb29-silent.mp4"
```

Open `http://127.0.0.1:8768/`, submit twice, and use the selection dropdown to
suggest and approve/reject each item. Ctrl-C in the independent Orca terminal
stops only that preview and its native child. Build evidence stays in authorized
scratch; no generated video, executable, object file or path log is committed.

### Explicit content-only local persistence

Baseline: `7f62618c7f425de766db5b1456b03724010702de`.
`education_web.py serve --queue-store FILE.json` explicitly opts the native
host into local persistence. Without this flag, the queue remains memory-only.
The store is a JSON array of the existing `Video` type, in submission order:
**only `title` and `description` are written**. It contains no request identity,
approval/rejection/revocation, suggestion, policy result, active selection,
playback state or permit. Only new submissions write the file; approval and
selection do not touch it. Foundation's atomic file replacement is used, and a
failed write leaves the in-memory queue unchanged.

On startup the host accepts only the two exact synthetic fixtures, restores
them through normal queue submission (including native pending policy calls),
then clears selection. All entries start pending with no teacher decision,
evidence or permit. Request keys and media URLs now include a newly generated
per-process UUID namespace plus the existing request number, so prior-run keys
do not address restored entries. The native session/request counters retain
their existing process-local semantics; the trusted host maps the new key to
the entry before applying selection and the existing Rattle permit path. No
Rattle, `Replay` or `ApprovalDemo` source changed. The server checks native
startup before binding its loopback listener, so a restore failure does not
advertise a working preview.

The page shows restored entries with no selected dropdown item. Its existing
offline cleanup and retry polling recover the new queue in the same open tab;
neither a saved approval nor a cached player can start playback after restore.
The user must explicitly select an item, regenerate its suggestion and supply
a new synthetic teacher approval before the native gate permits its media.

From an independent authorized scratch checkout, using a fresh build output:

```sh
src=rattle/reference/stage0/macos
PERSIST_OUT="$SCRATCH/education-persist-7585e5-build"
QUEUE_STORE="$SCRATCH/education-persist-7585e5-queue.json"
/usr/bin/python3 -I -B "$src/education_web.py" build \
  "$SCRATCH/approval-native-4dfb-emit/approval/generated.s" "$PERSIST_OUT"
/usr/bin/python3 -I -B "$src/education_persistence_test.py" \
  "$PERSIST_OUT/education-swift" "$SCRATCH/education-persist-7585e5-tests"
/usr/bin/python3 -I -B "$src/education_web.py" serve "$PERSIST_OUT/education-swift" \
  --port 8769 --synthetic-media "$SCRATCH/education-media-dfb29-silent.mp4" \
  --queue-store "$QUEUE_STORE"
```

Keep this synthetic store in authorized scratch, with one service process
using it. The minimal store does not implement concurrent-writer coordination,
schema migration, deletion or power-loss durability guarantees. It is not an
account database or a persistence mechanism for authorization. Existing
memory-only operation remains available by omitting `--queue-store`.

Actual acceptance used another independent checkout, existing Apple/Python
tools, existing validated native assembly and the same original silent MP4.
Configured model: `openai/gpt-6.1-sol`; initial AppleClamshellState: `No`.
An Orca-managed keep-open terminal served only `127.0.0.1:8769`; the original
`8765`–`8768` previews and their states were preserved. Normal clicks in a new
isolated Orca browser profile submitted algebra then dance, approved algebra
and played it (`0.1675` → `0.4685` seconds, 10 decoded frames). The actual store
was inspected after approval and contained just those two title/description
objects in that order.

Ctrl-C stopped Python PID 69387 and native child PID 69402; process inspection
confirmed their exit. Restarting the same command created Python PID 69817 and
native child PID 69832. Without reloading the page, both entries returned in
order with new request keys, `pending`, `approval=none`, policy result 3, no
selected item and zero media reads. The old player stayed paused; its source,
time and ready state were cleared. A fresh educational suggestion still did not
load media. Only a fresh approve click played (`0.1842` → `0.4859`, 10 frames,
`paused=false`, `readyState=4`), leaving the other restored item pending.

The real native-host persistence test passed 25 checks across four processes:
content-only ordered bytes, unchanged file after approval, clean restore,
fresh keys, old-key rejection, reapproval, opt-in behavior and failed-write
rollback. All test hosts exited. The existing real HTTP/Swift/native media
regression also passed 67 checks and released its ephemeral listener. Build
validation checked all three native definitions and direct calls. No store,
media, executable, object, log or other test artifact is committed.

Open `http://127.0.0.1:8769/`; Ctrl-C in its independent Orca terminal stops
only that service and native child. The JSON content file remains for the next
explicit launch. This is a local service-process restore test in Orca Chromium,
not an iPad, OS or browser reboot test. No installation, real data/media,
account, external API, device, proof or cryptanalysis was involved.

### Synthetic student and teacher views

Baseline: `de5dbc188b6093c6377d81fb6ff1086ae34bcf83`.
The existing page now has two clearly labeled, accessible navigation links:
`/#student` (the default view) and `/#teacher`. This is **only a synthetic local
role demonstration**: anyone can switch views, and no real authentication,
teacher-identity check, account model or multi-student isolation is provided.
The disclaimer is visible in both views. Only the HTML page changes; Python,
Swift, content persistence and all native Rattle permit paths remain unchanged.

* The student view submits exact synthetic samples, selects the shared active
  queue item, reads its state, and plays only when its existing native permit
  is established. It does not display teacher decision controls.
* The teacher view shows pending counts and all queue states, generates the
  existing offline suggestion and supplies approve/reject/revoke fixture
  events. Its review selection is local to that browser page and does not
  change the student's shared active selection. It never loads media, even
  when the shared active item is permitted.
* Both views poll shared state every 500 ms, including when no media is loaded,
  so a teacher sees new submissions and a student sees a teacher decision.
  Queue options and live detail content are rebuilt only on relevant changes;
  ordinary state polls do not replace an unchanged dropdown or repeatedly
  announce the same detail content. User actions arriving during a background
  state fetch retain their target for the following event.

Switching the student's request still clears the old player before selecting
the new item. Switching the same page from student to teacher also clears its
player; returning to student can play only under the retained current native
permit. Rejecting B leaves A's approval intact, and teacher review of A while
the student has B selected does not start A. These are display/workflow roles,
not server-side authorization boundaries. All student tabs still share the
existing single active selection; teacher review is not a second playback
selection.

Acceptance used a fresh authorized scratch checkout, the existing validated
`education-persist-7585e5-build/education-swift` binary and original silent MP4,
and one Orca-managed keep-open service on `127.0.0.1:8770`. The existing
`8765`–`8769` previews, files and states were preserved. Configured model:
`openai/gpt-6.1-sol`; initial measured AppleClamshellState: `No`. No installation,
real account/media/device, external API, proof or cryptanalysis was involved.

Two separate tabs in a new isolated Orca browser profile were operated using
normal submit, selection, suggestion, approve/reject and navigation clicks:

1. Student submitted A; teacher saw one pending item without a page reload.
   Suggestion alone produced policy allow but no permit, no source and zero
   media reads in the student tab.
2. Teacher approved A; the student tab played (`1.1217` → `1.4238` seconds,
   34 decoded frames, `paused=false`, `readyState=4`). The teacher tab retained
   no source, `readyState=0` and zero media resource requests.
3. Student submitted B; the old A player was paused and the new element had
   empty source, time 0, `readyState=0` and zero buffered ranges. Teacher
   suggested and rejected B; student saw rejection and no playback while A's
   approval remained intact.
4. Teacher review of A left the student's active B selection unchanged.
   Student then selected A and played (`0.2766` → `0.5783`, 15 frames), leaving
   B rejected. Clicking the role navigation to teacher cleared the local
   player and set `aria-current="page"`; returning to student retained the
   original queue decisions and native permit requirement.

Desktop checks at **1280×900** used the DOM, accessibility trees and viewport
geometry: correct visible controls/labels for each role, active navigation and
no horizontal overflow or out-of-viewport controls. Narrow-screen checks at
**390×844 CSS pixels** used normal submission/approval/rejection/selection
operations, DOM/accessibility information, geometry checks and visual review
of the two authorized narrow-view screenshots. Both views had document width
390 with no overflowing controls; teacher buttons wrapped and request details
wrapped instead of widening the page. Desktop screenshots were not visually
reviewed. This is viewport testing in the existing Orca Chromium browser,
not a physical phone/tablet or mobile-browser test.

The existing real HTTP → Swift → native Rattle media regression passed all
67 checks with this page; its ephemeral listener was released. No generated
media, screenshots, binaries or logs are committed. Launch from this checkout:

```sh
/usr/bin/python3 -I -B rattle/reference/stage0/macos/education_web.py serve \
  "$SCRATCH/education-persist-7585e5-build/education-swift" --port 8770 \
  --synthetic-media "$SCRATCH/education-media-dfb29-silent.mp4"
```

Open `http://127.0.0.1:8770/#student` and
`http://127.0.0.1:8770/#teacher` in separate tabs, or use the navigation links.
This preview uses the default memory-only queue; content persistence remains
an explicit opt-in as documented above. Ctrl-C in this independent Orca terminal
stops only this preview and its native child. Synchronization remains
cooperative polling, with the same already-delivered-byte limitations as the
single-view prototype.

### Reproduce unchanged approval polls

Use the memory-only `serve` command above with the default host. Keep the
student tab visible and inspect `POST /event` in the browser's Network panel.

1. Reload `/#student`. The first `state` response is `200` with a full JSON
   snapshot and `X-State-ID`. While idle, the page polls about every 500 ms
   with that ID. The server still checks native state on every poll. If the
   snapshot and ID match, it returns `204` with the same ID and no body. The
   page skips rendering. Observe this with one tab before opening another.
2. Submit the algebra sample. In `/#teacher`, select that request, generate the
   offline suggestion and approve it. Wait for the student to receive a full
   `200` snapshot with `simulated_permit: true` and start playback. Revoke the
   approval. The next student poll returns another full `200` snapshot with
   `approval: revoked` and `simulated_permit: false`; playback stops.
3. Submit and approve a fresh algebra request. During playback, stop this
   server with Ctrl-C. On a failed poll the page clears the ID, queue display,
   simulated permit and media source. Restart the same command on the same
   port. Without reloading, the tab fetches a full snapshot of the empty queue.
   With [content persistence](#explicit-content-only-local-persistence) enabled
   across both runs, entries instead return pending with fresh keys, no
   selection and no approval or permit.

From the repository root, set `DEFAULT_HOST` and `GRADE_HOST` to the existing
`education-swift` executables built without and with `--grade-gate`, respectively,
and `MEDIA` to the silent synthetic MP4. The recorded HTTP regressions passed
67 default and 220 four-condition checks. The latter includes unchanged polls
and a fresh snapshot after revocation.

```sh
src=rattle/reference/stage0/macos
/usr/bin/python3 -I -B "$src/education_web_test.py" "$DEFAULT_HOST" "$MEDIA"
/usr/bin/python3 -I -B "$src/education_grade_web_test.py" "$GRADE_HOST" "$MEDIA"
```

In separate local synthetic measurements, each idle queue was observed for
20 seconds (40 polls). Total response body bytes fell from 84,680 to 0 for
5 entries and from 1,361,120 to 0 for 100 entries. DOM mutation batches fell
from 40 to 0 in both cases. These figures cover only response bodies and DOM
mutations in those runs. Requests and response headers still use network traffic.

### Local revocation timing and pilot checks

In six local runs at `855d0f36a6a85459db4f3c4222d61354d04afffc` with the
student page visible, playback paused and the media source cleared 27.5–482.6 ms
after the teacher clicked Revoke (median 256.3 ms). From the start of the next
student poll to source removal took 2.0–6.9 ms. All six post-revocation media
requests returned `403`. These timings describe the sample, not a latency bound.

In two separate runs, navigating away and going Back created a new student
document each time. The control retained permission to play. When the teacher
revoked approval while the student was away, the first observation about 254 ms
after going Back showed no permit, paused playback, an empty source and no new
media reads. That observation does not establish what appeared in the first frame.

Ordinary tab switches in Orca left the student page `visible`. Navigating away
made it `hidden`, but Back rebuilt the page. Three pilot checks remain open:
revoke while the same student tab is genuinely hidden, restore the previous
document from the back/forward cache, and repeat both cases on a managed iPad.
For each case, confirm the document identity and visibility transitions, then
check for stale playback or new media reads from the moment of return. The
revoked page should have no permit, paused playback and an empty source.

## What is checked by the default regression

1. [Baseline](https://github.com/anthropics/rattle/commit/3237c1496bb7566637d2bacf51c67d8c984d4e56)
   `3237c1496bb7566637d2bacf51c67d8c984d4e56`: use `reference/stage0/src/Lib.antt`
   through `main_id`, replacing the later backend's `Source` import with the
   default limits. Parse the source bytes and pass the full parsed record to
   naming and translation. The minimal `core` exposes `ops` with the `Drop`
   trait extracted from `library/core/src/ops.rt`. Array cases also declare
   `#[lang = "copy"] pub trait Copy {}` in `marker` for elaboration. Require empty failure and skip
   lists. Require one code definition for each constant case. For the call,
   check two distinct definitions, both signatures and the complete bodies,
   including the argument, direct call to the helper's ID and returned result.
2. [Community PR #3](https://github.com/anthropics/rattle/pull/3), pinned to
   `ddc716f99270bf677b37b4ac7c32371ebed834c1`: patch `Scalar.antt` and declare a probe module in the
   exported `bootstrap/apple` project. Pass the entry and complete definition list
   to `render_main mac` once per program. Require `none` for all negative cases.
   Use the first string of the successful result as assembly without edits.
3. Check the assembly shape and bytes, then link with Apple clang (`-arch arm64`).
   Require `LC_MAIN` to point to the sole eight-byte `__TEXT,__text` section at
   `_main`. Check the linked bytes encode `mov w0, #imm; ret` (`00008052c0035fd6`
   for 0, `40058052c0035fd6` for 42, `a0048052c0035fd6` for 37) before running
   under `arch -arm64` with a five-second timeout and checking the exit status.

## Private array storage

The array cases check that MIR contains the literals, two array slots, construction,
an aggregate load and an element address. The patch resolves the generic array
type in the instantiated context and accepts only `[u8; N]` for lengths 1 through 8,
16 and 32.
Construction requires exactly that many copies of known bytes. Within the scope it
tracks constants and single-store slots, including the frontend's two-block copy
and repeated loads of a constant `usize` index. A projection records its base
and selected byte; loading it requires the base slot to still be live.

Only one live byte may leave the scope. Constant indices still fold to a byte
without runtime array allocation. Selecting
the last byte for lengths 1 through 8 must give native exit statuses 13, 22, 37,
42, 5, 6, 7 and 8 respectively. The 16-byte and 32-byte cases read indices 15
and 31 and must exit with 61 and 93 respectively. Selecting the middle byte of `[10, 20, 37]`
must give 20. For each length, an index equal to the length
must translate but fail the renderer's element lookup before linking.

For a standalone local `[u32; 2]`, run the scalar export check with a fresh output path:

```sh
/usr/bin/python3 -B rattle/reference/stage0/macos/test.py --check-words "$ANTT" "$OUT"
```

`words.rt` reads both constant indices from parameter and literal pairs. The
arm64 C host checks 64 input pairs (256 calls), including high-bit values and
`UINT32_MAX`. The unused `usize` argument varies independently of the literal
selection. Expect `words pairs=64 calls=256 mismatches=0`.

`storage.patch` matches one initializer and the frontend's two projections
of the same slot and constant `usize` index. It checks both sources, including
the unselected lane, and forwards only the final `u32` load. `WordsMir.antt.in`
requires both indices to render and rejects malformed slots, sources, types,
projection chains and out-of-range indices before emitting the original exports.

For one update followed by a read of a standalone pair, use a fresh output directory:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-words-write "$ANTT" "$OUT"
```

`words_write.rt` exports four `(u32, u32, u32) -> u32` functions. Each builds
`[x, y]`, writes `z` at index 0 or 1 and reads either index. The arm64 C host
updates its own array for every triple of eight values, including `UINT32_MAX`.
Expect `words_write triples=512 calls=2048 mismatches=0`.

`storage.patch` forwards the replacement only when the two constant `usize`
indices agree. `WordsWriteMir.antt.in` checks all four combinations and rejects
wrong slots, projection pointers, types, broken copies, reused temporaries,
dynamic or out-of-range indices and repeated updates. This path requires one
private `[u32; 2]` slot and a final scalar load.

For a conditional update of that standalone pair, use a fresh output directory:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-words-conditional "$ANTT" "$OUT"
```

`words_conditional.rt` exports four `(u32, u32, u32, u8) -> u32` functions.
Each starts with `[x, y]`, executes `if flag == 1 { a[w] = z; }` and returns
`a[r]` after the join. Only equal constant indices and a flag of exactly 1
select `z`. The arm64 C host updates its own array for all four index pairs,
512 input triples and flags 0, 1, 2 and 255. Expect
`words_conditional triples=512 calls=8192 mismatches=0`.

`WordsConditionalMir.antt.in` checks the complete scalar export, including
the miss exiting the inner block, the hit exiting both blocks and the unit
join. Both projections for each access must use the same private slot and
the checked scratch pointer. Even for different indices, malformed copies,
types, temporary reuse, extra stores and dynamic or out-of-range indices
must be rejected before forwarding the original lane.

For a conditional update through a local struct's only field, use a fresh
output directory:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-word-field-conditional "$ANTT" "$OUT"
```

`word_field_conditional.rt` builds `M { words: [x, y] }`, executes
`if flag == 1 { m.words[w] = z; }` and returns `m.words[r]` after the join.
The arm64 C host updates its own struct for all four constant index pairs,
512 input triples and flags 0, 1, 2 and 255. Expect
`word_field_conditional triples=512 calls=8192 mismatches=0`.

The matcher uses the declared layout for initialization, the single write
and the final read. `WordsConditionalMir.antt.in` runs the same branch and
copy checks for standalone and single-field pairs. For the struct it also rejects a missing field,
wrong root type, variant or field at each of the four address calculations.

For a conditional update beside a `u8` literal in either field order, use a
fresh output directory:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-tagged-words-conditional "$ANTT" "$OUT"
```

`tagged_words_conditional.rt` exports `(u32, u32, u32, u8) -> u32` functions.
Words first starts with `[x, y]` and tag 7; tag first uses 255 and `[y, x]`.
Only `flag == 1` replaces one constant lane with `z`. The read after the join
returns the original lane unless that lane was replaced. The arm64 C host
updates independent structs for all four write/read pairs, 512 input triples
and flags 0, 1, 2 and 255. Expect
`tagged_words_conditional triples=512 calls=16384 mismatches=0`.

The tagged MIR probes check both layouts, including the literal's range and
copy chain, the slot and all four field projections, scratch reuse, the guard
and the single write's exit.

To return the untouched tag instead of a word, use a fresh output directory:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-conditional-tag "$ANTT" "$OUT"
```

`conditional_tag.rt` exports twelve `(u32, u32, u32, u8) -> u8` functions.
Each builds a local struct with a `[u32; 2]` and a literal `u8` in either
field order. Only `flag == 1` writes `z` to constant index 0 or 1. After
checking the write and both paths to the unit join, the backend can return
the original literal for a direct load of the sibling tag from that same
struct. Parameter tags and wider tags are outside this rule.

The MIR probes reject mismatched roots, types, fields, copies, temporaries,
guards, joins, indices and returns. The arm64 C host updates independent
structs for tags 0, 7 and 255, flags 0, 1, 2 and 255 and 512 input triples.
Expect `conditional_tag triples=512 calls=24576 mismatches=0`.

For an unconditional update and read through a local struct's only field, use a fresh
output directory:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-word-field-write "$ANTT" "$OUT"
```

`word_field_write.rt` builds `M { words: [x, y] }`, writes `m.words[w] = z`
and returns `m.words[r]`. For constant `(w, r)` values 00, 01, 10 and 11,
the results are `z`, `y`, `x` and `z`. The arm64 host updates an independent
C struct for each triple. Expect `word_field_write triples=512 calls=2048 mismatches=0`.

For the single-field struct, `WordFieldWriteMir.antt.in` varies each
write and read projection separately: both addresses on each side must use
the same typed root, variant and field. It also checks scratch reuse and
rejects wrong types, dynamic or out-of-range indices and a second write.

To check the same update with a `u8` sibling in either declaration order,
use a fresh output directory:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-tagged-words-write "$ANTT" "$OUT"
```

`tagged_words_write.rt` starts with `[x, y]` for words first and `[y, x]`
for tag first. For each layout, `tagged_words_write.c` updates an independent
C struct and checks all four write/read combinations on arm64. Expect
`tagged_words_write triples=512 calls=4096 mismatches=0`.

The single-write rule reuses the direct-read layouts: a standalone pair or
a local single-variant struct containing just `[u32; 2]` and optionally one
`u8` literal. `TaggedWordsWriteMir.antt.in` tests both field orders. All four
address projections must name the same slot and array field, and the final
read must reuse the non-null scratch pointer. The probes reject wrong types,
out-of-range tags, nonconstant or out-of-bounds indices and repeated writes.

For a dynamic `usize` read of a standalone pair, use a fresh output directory:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-guarded-words "$ANTT" "$OUT"
```

`guarded_words.rt` exports `(u32, u32, usize) -> u32` functions with the shape
`if i < 2 { let a: [u32; 2] = [x, y]; a[i] } else { 7 }`. The second export
reverses the pair and returns `4294967294` on a miss. The patch checks the
whole branch, both exits and the result join. Both element addresses must use
the initialized private slot and copies of the same guarded local. Two 64-bit
equality tests select lane 0 or 1; all other indices return the original `u32`
literal. No array address is emitted. Unguarded dynamic accesses remain unsupported.

`GuardedWordsMir.antt.in` checks accepted reads and rejects malformed guards,
copy chains, joins, slots, types and projections before rendering both exports.
The arm64 C host compares 64 pairs at indices 0, 1, 2, 3, `UINT32_MAX`, 2^32,
2^32 + 1, 2^63 and `SIZE_MAX`. Expect
`guarded_words hits=256 misses=896 mismatches=0`.

For a guarded write followed by a same-index or fixed-index read, use a fresh directory:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-guarded-words-write "$ANTT" "$OUT"
```

`guarded_words_write.rt` takes `(x: u32, y: u32, z: u32, i: usize)`. Only the
`i < 2` arm creates a standalone `[u32; 2]`, writes `a[i] = z` once and returns
`a[i]`, `a[0]` or `a[1]`. Reading the written lane forwards `z`. For a
different lane the original constructor order matters: with `[y, x]`,
writing at 1 leaves `a[0] == y`, and writing at 0 leaves `a[1] == x`.
Misses return the original `u32` literal (7 or 4294967294), even for a
fixed read. `GuardedWordsWriteMir.antt.in` checks both
index chains, the private root, typed temporaries, shared address scratch,
guard, exits and returned value. Other dynamic stores remain unsupported.
The test checks two 64-bit index comparisons per export with `otool`.
The arm64 C host compares all four exports for 512 triples at the nine
indices above, including values whose low 32 bits are 0 or 1. Expect
`guarded_words_write hits=4096 misses=14336 mismatches=0`.

For a standalone pair initialized **before** the guard, use a fresh directory:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-pre-guard-words "$ANTT" "$OUT"
```

`pre_guard_words.rt` uses the same scalar signature with
`let a: [u32; 2] = [x, y]; if i < 2 { a[i] } else { 7 }`. Two more exports
reverse the inputs and read `a[0]` or `a[1]`. The slot now encloses both arms.
The patch checks the constructor and store, both projections of that slot,
the unsigned `usize` comparison, both exits and the shared result through the
return. Only the checked local or a `usize` literal 0 or 1 may select a lane.
Even for a fixed lane, all other guard inputs return the original `u32`
fallback. This shape excludes struct fields and intervening writes.

`PreGuardWordsMir.antt.in` tests all three index forms and rejects malformed
initialization, guards, projections, loads and joins. The arm64 C host compares
the three exports over the same 64 pairs and nine indices as `guarded_words`,
including 2^32, 2^32 + 1 and `SIZE_MAX`. Expect
`pre_guard_words hits=384 misses=1344 mismatches=0`.

For a local struct constructed inside the true arm, use a fresh output directory:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-guarded-field "$ANTT" "$OUT"
```

`guarded_field.rt` uses the same scalar signature and fallbacks with
`if i < 2 { let m = M { words: [x, y] }; m.words[i] } else { 7 }` and a
reversed pair. The patch checks that `M` has just one `[u32; 2]` field,
follows the pair through the struct constructor and store, and requires both
addresses to project field 0 of the same slot using the guarded index. It
reuses the standalone pair's full-width comparisons.

`GuardedFieldMir.antt.in` checks valid reads and rejects mismatched declarations,
constructors, sources, slots, projections, types, guards and writes. The arm64
C host checks the same 64 pairs and nine indices as `guarded_words`, including
2^32 and `SIZE_MAX`. Expect `guarded_field hits=256 misses=896 mismatches=0`.

For a local struct constructed **before** the guard, use a fresh directory:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-pre-guard-field "$ANTT" "$OUT"
```

`pre_guard_field.rt` exports `(u32, u32, usize) -> u32` functions with
`let m = M { words: [x, y] }; if i < 2 { m.words[i] } else { 7 }` and a
reversed pair with fallback 4294967294. The slot encloses both arms. The
patch checks the single `[u32; 2]` field and its initialization, then requires
both addresses to project field 0 of that slot using the same checked `usize`.
Both arms must feed the same result. Full-width comparisons select lanes 0
and 1 and preserve the fallback for every other index. Fixed indices,
separately bound fields and writes are outside this path.

`PreGuardFieldMir.antt.in` checks valid reads and rejects mismatched layouts,
initializers, guards, slots, fields, indices and joins. The arm64 C host tests
64 input pairs and nine indices including 0, 1, 2, 2^32, 2^32 + 1 and
`SIZE_MAX`. Expect `pre_guard_field hits=256 misses=896 mismatches=0`.

For a guarded read with a `u8` tag before or after the pair, run:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-guarded-tagged-words "$ANTT" "$OUT"
```

`guarded_tagged_words.rt` constructs a local single-variant struct inside the
`i < 2` arm and reads `m.words[i]` directly. The scalar exports use `[x, y]`
and `[y, x]` respectively. The backend checks the `u8` literal and copies in
declaration order, then requires both addresses to project the declared pair
from the initialized slot with the same guarded index. Two full-width `usize`
comparisons select the inputs for 0 and 1; all other indices return the
original fallback (7 or 4294967294). Separately bound arrays and writes are
outside this dynamic path.

`GuardedTaggedWordsMir.antt.in` checks both orders and rejects malformed tags,
declarations, sources, temporaries, guards, stores and projections. The arm64
C host compares 64 ordered pairs at nine indices including 0, 1, 2, 2^32,
2^32 + 1 and `SIZE_MAX`. Expect `guarded_tagged_words hits=256 misses=896 mismatches=0`.

For the same two layouts constructed **before** the guard, use a fresh directory:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-pre-guard-tagged-words "$ANTT" "$OUT"
```

`pre_guard_tagged_words.rt` initializes the slot before `if i < 2`, so it
encloses both arms. Only a single variant with `[u32; 2]` and a literal `u8`
tag in declaration order qualifies here. Both addresses must project the pair
(field 0 or 1) from that slot using the same full-width `usize` checked by the
guard. The true arm must skip the fallback and both arms must join at one result.

`PreGuardTaggedWordsMir.antt.in` checks both orders and rejects malformed tags,
layouts, stores, bounds, projections, indices and joins. The arm64 C host checks
64 ordered pairs at nine indices including 0, 1, 2, 2^32, 2^32 + 1 and `SIZE_MAX`
against explicit lane choices and fallbacks 7 and 4294967294. Expect
`pre_guard_tagged_words hits=256 misses=896 mismatches=0`.

For direct constant reads of a local array field, choose a new output directory:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-word-field "$ANTT" "$OUT"
```

`word_field.rt` returns `m.words[0]` or `m.words[1]` from a local single-variant
`M { words: [u32; 2] }` initialized with two parameters or two literals.
`word_field.c` compares all four scalar exports against an independent C struct
for 64 ordered pairs, including high-bit patterns and `UINT32_MAX`. Expect
`word_field pairs=64 calls=256 mismatches=0`.

`storage.patch` checks the single-field declaration, the array constructor and
both copies into the wrapper, then checks the initializing store and both
`element_of(field_of(...))` projections against the same slot and type.
`WordFieldMir.antt.in` exercises both indices and rejects malformed declarations,
sources, copies, stores, projections, pointer escape and invalid indices.

For a local single-variant struct with exactly `words: [u32; 2]` and `tag: u8`
in either declaration order, run:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-tagged-words "$ANTT" "$OUT"
```

`tagged_words.rt` reads `m.words[0]` and `m.words[1]` directly in each order.
It reverses the input pair for the tag-first struct. `tagged_words.c` checks
the four scalar exports against two independent C structs on arm64. Expect
`tagged_words pairs=64 calls=256 mismatches=0`.

The tag must be an in-range `u8` literal. `storage.patch` checks its copies,
the array copies and both constructor operands in declaration order. Both
addresses must project the declared array field of the same local slot.
`TaggedWordsMir.antt.in` checks both indices and rejects malformed declarations,
swapped operands, broken copies, temporary reuse, inconsistent projections,
direct element stores and invalid indices. Only the selected `u32` leaves the slot.

For `tag: u64` in either position, use a fresh output directory:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-wide-tagged-words "$ANTT" "$OUT"
```

`wide_tagged_words.rt` reads the local `[u32; 2]` field at constant index 0 or 1.
`wide_tagged_words.c` compares twenty scalar exports with independent C structs on
arm64, including reversed lanes, high-bit inputs and two unused extra parameters.
Eight exports take `(u32, u32, u64) -> u32`. Four use a literal tag and four
initialize the tag from the third argument. Both groups cover both field orders
and both indices with six third arguments, including 2^32, 2^63 and 2^64 − 1.
Only the checked local copy of argument 2 can start the runtime tag copy chain.
The MIR checks reject a direct use of argument 2, skipped copies, writes and
returns other than the selected lane for this signature.
Expect `wide_tagged_words pairs=64 calls=3840 mismatches=0`. The returned lane cannot
reveal a truncated tag, so the runner also checks the lowered `u64` literals
0, 7, 256, 2^32 and 2^64 − 1 in both orders. `WideTaggedWordsMir.antt.in`
rejects overflow, width mismatches, broken copies, temporary reuse, wrong roots,
invalid indices and incorrect returns.

For a single straight-line write before the read, use a fresh output directory:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-wide-tagged-words-write "$ANTT" "$OUT"
```

`wide_tagged_words_write.rt` takes three `u32` arguments (two initial lanes and
the replacement) and, for the eight `_arg` exports, a fourth `u64` argument.
`wide_tagged_words_write.c` checks both field orders and all four write/read
index pairs on arm64 with literal tags and six runtime tags including 2^32,
2^63 and 2^64 − 1. Expect `wide_tagged_words_write triples=512 calls=28672 mismatches=0`.
The runner checks the lowered literals 2^32 and 2^64 − 1 in both orders.
For `(u32, u32, u32, u64) -> u32`, the tag must come from the checked local
copy of argument 3 and the replacement from the copy of argument 2. Only a
single unconditional constant-index write followed by a constant-index lane
read is supported. `TaggedWordsWriteMir.antt.in` rejects literal substitution,
skipped copies, wrong types or projections, scratch misuse, invalid indices
and returns other than the selected lane.

For a single conditional write, use a fresh output directory:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-wide-tagged-words-conditional "$ANTT" "$OUT"
```

`wide_tagged_words_conditional.rt` writes one lane only when `flag == 1`, then
reads a lane or the untouched tag after the join. The arm64 C reference checks both local
field orders, all four write/read index pairs and flags 0, 1, 2 and 255.
The eight `_arg` exports take `(u32, u32, u32, u8, u64) -> u32`. The last
argument supplies the tag, tested with 0, 1, 256, 2^32, 2^63 and 2^64 − 1.
The four `_tag` exports take the same arguments and return `u64`. For each
write index, `wide_tagged_words_conditional.c` compares all 64 bits against the
other field of its own local struct. Both branches preserve the tag, so after
checking the store, join and direct sibling load the backend forwards argument 4.
Expect `wide_tagged_words_conditional triples=512 calls=163840 mismatches=0`.
The runner checks the lowered `u64` literals 2^32 and 2^64 − 1 on the original
exports and the `u8` guard on all twenty. Since the lane result cannot expose
tag substitution, `WordsConditionalMir.antt.in` also checks that only the
checked copy of argument 4 can supply the runtime tag. It rejects malformed
copies, projections, branches, joins and returns in both layouts.

To read a literal `u64` tag after the same conditional write, use a fresh
output directory:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-wide-conditional-tag "$ANTT" "$OUT"
```

The runner generates twenty exports in `wide_conditional_tag/main.rt`, crossing
both field orders and write indices with tags 0, 7, 256, 2^32 and 2^64 − 1.
`wide_conditional_tag.c` compares all 64 result bits for flags 0, 1, 2 and 255.
Expect `wide_conditional_tag triples=512 calls=40960 mismatches=0`.
After validating the store and join, the backend requires a direct load of the
other field from the same local, with matching tag, temporary and return types.
Both paths preserve the literal, so the return needs no runtime comparison.
Field bindings and runtime indices remain unsupported for the wide layout.

For `let a = m.words; a[0]` and `a[1]` on the single-field struct, use a fresh output directory:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-bound-words "$ANTT" "$OUT"
```

`bound_words.rt` builds the same `M` from two `u32` parameters or two high-bit
literals (with an unused `usize` parameter). `bound_words.c` checks both indices
against the original inputs and literal values. Expect
`bound_words pairs=64 calls=256 mismatches=0`.

Here the frontend constructs `M` before the array slot opens. The patched backend
matches the straight-line function while the constructor types and copy chain
are still visible. It checks that `extract` reads variant 0, field 0 of that
binding and initializes the fresh array slot, then reuses the constant-index
checks for both projections and the final `u32` load. `BoundWordsMir.antt.in`
checks both indices and rejects wrong declarations, sources, fields, temporary
reuse, slot mismatches, writes and invalid indices. These word checks cover
constant reads only; runtime indices, writes, physical layout and aggregate ABI
are outside their scope.

For `let a = m.words; a[0]` and `a[1]` with a `u8` tag in either field order:

```sh
/usr/bin/python3 -IB rattle/reference/stage0/macos/test.py --check-bound-tagged-words "$ANTT" "$OUT"
```

`bound_tagged_words.rt` reverses the input pair for the tag-first struct.
`bound_tagged_words.c` compares all four scalar exports with C on arm64. Expect
`bound_tagged_words pairs=64 calls=256 mismatches=0`.

The bound path reuses the direct read's literal tag and constructor checks.
The declaration must match the construction order, and `extract` must read
variant 0 of the bound value, field 0 for words-first or 1 for tag-first.
Only the extracted array enters the fresh slot. `BoundTaggedWordsMir.antt.in`
checks both indices in both orders and rejects mismatched declarations,
copies, fields, sources, slot types, reused temporaries, writes and invalid
indices. The same constant-read restrictions apply as for the single field.

For `[u8; N]` with known values and `N` from 1 through 8, 16 or 32, the patched backend
also accepts a runtime `usize` register. Run the focused export check from the
repository root with an existing AnTT binary and a fresh output path:

```sh
/usr/bin/python3 -B rattle/reference/stage0/macos/test.py --check-pick "$ANTT" "$OUT"
```

One arm64 executable checks all 84 valid indices across the ten arrays in
`PICKS`, plus the constant middle byte 20 of `[10, 20, 37]`. For each length,
the C host rejects an index equal to the length before calling the export.
Plain Rattle requires an in-bounds index; it specifies no out-of-range byte.
The generated unsigned 64-bit comparison skips `udf` only below the array
length, then selects immediates without reading array memory. Lengths 1 through
8 use individual bytes. For lengths 16 and 32, `i >> 3` selects a packed
64-bit word. A variable right shift by `(8 * i) modulo 64` and `uxtb` extract
the byte. The full index is checked before either shift.

The same executable calls `pick_pair(x: u8, y: u8, i: usize)` with four host
byte pairs, including `(0, 255)` and `(255, 0)`, at both valid indices. This
path accepts two live `u8` registers for `[x, y]` or one register and one
literal in either order. The mixed cases `[37, x]` and `[x, 7]` run at both
indices with `x` equal to 0 and 255. After checking the full index against 2
(`x2` for two parameters, `x1` for one byte parameter), the export returns
the selected register or immediate without materializing the array.

`pick_triple(x: u8, y: u8, z: u8, i: usize)` selects from three distinct
byte registers after checking `x3` against 3. The host checks all three
indices for `(0, 128, 255)` and `(255, 7, 0)` in the same executable.
For `(x, y)` equal to `(0, 255)`, `(255, 0)` and `(53, 201)`, it also checks
every index of `[37, x, y]`, `[x, 128, y]`, `[x, y, 7]` and `[1, x, 254]`.
The repeated sources in `[x, y, x]` and `[x, 128, x]` check that both outer
indices return the original `x` even though `w0` also holds the result.
The guard uses `x2` for two byte parameters and `x1` for one.

Arrays containing registers share one selection path for lengths 2 through 7.
The same executable checks every index of `[a, b, c, d]`, `[37, a, 128, b]`
and `[a, b, a, b]` with `(0, 255, 7, 128)` and `(201, 53, 255, 0)`. The
four-parameter case checks `x4` against 4; the other two check `x2`.

`host5`, `host6` and `host7` take five, six or seven byte arguments followed by
a `usize` in `x5`, `x6` or `x7`. The host checks every index with two sets of distinct bytes.
With seven bytes, all eight argument registers are live through the guard.
Arrays containing registers remain limited to seven elements.

For the `PICKS` fixtures, the 8-, 16- and 32-byte functions use 192, 100 and
188 bytes of code respectively, with no separate read-only data. The two
longer functions previously used 384 and 768 bytes. The test compares emitted
byte counts with linked instruction counts. This is a native code check, not
a proof.

## Private byte storage

The pinned renderer falls through to `none` for `with_storage`. The patch adds
a case to `Scalar.lower` for a fresh `non_null` local dead after the scope,
outside loops. It keeps incoming values live and accepts only u8 literal
assignments followed by one store and an immediate load through that same
pointer, then optionally a direct non-generic call taking the loaded byte.
The source must already occupy a u8 register. The load reuses its location;
no slot address is materialized. Other storage bodies fail closed.

The `escape` program passes `&x` to another function and `overwrite` writes a
local twice. Both must translate successfully, show the relevant operations in
`Mir.out`, and yield `std.Option.none` in `Probe.out`. These programs also use
nested storage, so they do not isolate a single reason for rejection.

The original `call/Mir.out` contains `Mir.call`. `Scalar.inline` lowers the callee
in the caller using the argument location. `call/code.out` shows only
`mov w0, #0x25; ret`: no native `bl` or `blr`. These bytes alone cannot
distinguish inlining from constant folding. The identity function has no
arithmetic to fold, so this case does not test a separate folding pass. The
renderer's second string is ignored; the regression checks execution, not a
proof of storage elimination or correctness of the emitted code.
