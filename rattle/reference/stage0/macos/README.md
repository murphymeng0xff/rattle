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

Only one live byte may leave the scope. The existing scalar emitter materializes
that byte, so there is no runtime array allocation or dynamic indexing. Selecting
the last byte for lengths 1 through 8 must give native exit statuses 13, 22, 37,
42, 5, 6, 7 and 8 respectively. The 16-byte and 32-byte cases read indices 15
and 31 and must exit with 61 and 93 respectively. Selecting the middle byte of `[10, 20, 37]`
must give 20. For each length, an index equal to the length
must translate but fail the renderer's element lookup before linking.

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
