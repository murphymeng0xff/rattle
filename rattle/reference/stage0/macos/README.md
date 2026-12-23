# Native constant returns on macOS arm64

This regression runs `fn main() -> u8 { 0 }` and `fn main() -> u8 { 42 }` through
selected stage0 definitions and a community Apple renderer. It tests the handoff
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
test exits 0; the final line is `42 run 42`. Each case keeps `main.rt`, the two
source trees, generated modules, `generated.s`, `main`, `entry.hex` and per-step
`.out` (stdout), `.log` (directory, command, timeout, stderr, sampled RSS and
elapsed time) and `.exit` files. Keep this directory local: logs contain paths.
AnTT runs one job at a time with 4 GiB limits and 180 seconds per evaluation.
The driver stops if the lid state is closed or unknown.

## What is checked

1. [Baseline](https://github.com/anthropics/rattle/commit/3237c1496bb7566637d2bacf51c67d8c984d4e56)
   `3237c1496bb7566637d2bacf51c67d8c984d4e56`: use `reference/stage0/src/Lib.antt`
   through `main_id`, replacing the later backend's `Source` import with the
   default limits. Parse the source bytes and pass the full parsed record to
   naming and translation. The minimal `core` exposes just `ops` with the `Drop`
   trait extracted from `library/core/src/ops.rt`. Require empty failure and skip
   lists and a single code definition for the resolved entry.
2. [Community PR #3](https://github.com/anthropics/rattle/pull/3), pinned to
   `ddc716f99270bf677b37b4ac7c32371ebed834c1`: declare a probe module in the
   exported `bootstrap/apple` project. Pass the entry and complete definition list
   to `render_main mac`. Use the first returned string as assembly without edits.
3. Check the assembly shape and bytes, then link with Apple clang (`-arch arm64`).
   Require `LC_MAIN` to point to the sole eight-byte `__TEXT,__text` section at
   `_main`. Check the linked bytes encode `mov w0, #imm; ret` (`00008052c0035fd6`
   for 0, `40058052c0035fd6` for 42) before running under `arch -arm64` with a
   five-second timeout and checking the exit status.
