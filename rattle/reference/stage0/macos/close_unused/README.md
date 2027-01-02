# Discarded Darwin close result: independent candidate

Apply `../close-unused.patch` **only** to the original
`eugenebokhan/rattle@53d89015f567d8f652be34c47e122b1d49bf63b3`
([anthropics/rattle PR #3](https://github.com/anthropics/rattle/pull/3)).
It changes only `rattle/bootstrap/apple/src/Scalar.antt`. It is independent of
`storage.patch`; do not combine the patches or substitute another Scalar pin.

The original Scalar Git blob is
`d2f5c8fba7a6b12c31653c050e4762657a3235ca`.
The exact patched Scalar SHA-256 is
`2edbf0e8bbd48b5f76b7a1f547a394d9d0edcbb01fb401680610013b08c2621a`.
The existing manifest and original Mach-O verification remain unchanged.

The optimization recognizes three linked result copies and the specific nested
block/exit continuation, and requires all four locals to be dead at its tail.
Only then may close omit result sign extension. The close call, fd preparation,
fresh allocation, state accounting, reclaim and original verification remain.
This is a narrow scalar-lowering candidate, not a general liveness proof.

## Reproduction

Prerequisites: Apple Silicon macOS, Python 3, the existing Apple command-line
tools, a static Git-free retained input tree admitted by
`../single_sample_inputs.json`, and an already built ARM64 AnTT executable.
No installation or network access is performed by the driver. The AnTT used by
the accepted runs has SHA-256
`b7a73b94d5dd96b2aef021092d3eb9855abfb1c9b5c7dd6464d2ac56ea910be6`;
the driver requires that hash. `INPUTS`, `OUTPUT` and `ANTT` below are
user-selected paths; `OUTPUT` must not exist and must be disjoint from `INPUTS`.

From this directory, first inspect the independent admission and patch stages:

```sh
python3 -B reproduce.py "$INPUTS" "$OUTPUT" --prepare-only
```

For the complete offline rebuild and runtime checks, select another fresh
`OUTPUT`, then run:

```sh
python3 -B reproduce.py "$INPUTS" "$OUTPUT" --antt "$ANTT"
```

For each of `control`, `positive`, `used_result` and `abcd`, the driver copies
exactly the 1,201 manifest entries to a fresh Git-free tree, runs the unchanged
retained admission **before** overlays, checks the original Scalar blob,
dry-runs and applies only this patch, then checks the patched SHA-256. The ABCD
fixture must equal the admitted original `multicall.rt`. It adds the selected
close fixture only after admission, invokes the original
`bash rattle/bootstrap/apple/build.sh macos SOURCE OUTPUT`, and keeps original
`antt check --no-cache` verification. Builds and executions use deny-network,
work-only-write sandboxes, with an explicit loopback `EPERM` probe. The driver
checks lid No, at least 10 GiB free, output below 200 MiB and a 20-minute budget;
failed checks stop with evidence retained. Outputs and logs belong only in the
selected output directory, outside the source checkout.

The complete command runs the unchanged `pipe_test.py` copied to `OUTPUT`.
To inspect or repeat only that observation after a successful build:

```sh
python3 -B "$OUTPUT/pipe_test.py"
```

The pipe test fills a dedicated stderr pipe to EAGAIN, restores blocking,
launches the child with its own stdout pipe and observes before draining stderr.
It requires live-child stdout EOF for `positive`, no EOF for `control`, then
confirmed SIGSTOP before release, the full filler plus exactly `DONE\n`, and
exit zero for both. It bounds the trial with an alarm and kills/reaps on error.
The rejection case is never executed.

## Acceptance evidence and this packaging check

This package uses the **byte-identity plus command-audit route**, not a new
compiler rebuild. `positive.rt`, `control.rt` and `pipe_test.py` are byte-for-byte
identical to the accepted synchronized test; `used_result.rt` equals the
accepted rejected fixture, and `multicall.rt` equals the admitted ABCD sample.
The public `--prepare-only` command passed for all four fresh trees, including
admission, deny-network probe, original blob, patch dry-run/application and
patched digest. The full build/observation command was audited against the
accepted drivers, but was not executed during packaging. The adapter
`reproduce.py` is new; it takes explicit input/tool/output paths rather than
depending on historical local directories.

| Accepted case | Original build result | Observation |
| --- | --- | --- |
| `control.rt` | 3 admitted, 0 rejected, 0 holes | No stdout EOF before release; then `DONE\n`, exit 0 |
| `positive.rt` | 3 admitted, 0 rejected, 0 holes | stdout EOF while child alive, confirmed SIGSTOP before release; then `DONE\n`, exit 0 |
| `used_result.rt` | 2 admitted, 1 rejected, 0 holes; exit 1 | `compiled` fails (`false` versus `true`); never run |
| `multicall.rt` | 3 admitted, 0 rejected, 0 holes | stdout `41 42 43 44 0a`, exit 0 |

The used-result rejection is specific to the supplied fixture; this does not
claim all uses of close results fail. The earlier minimal timing-only close
observation was independently inconclusive; the synchronized derived case is
the evidence for live-process EOF.

| Source | SHA-256 |
| --- | --- |
| `positive.rt` | `baf8c84f91090d319b2c6cad1047bd993a03510b3ab0abb79d9fe7a8182b4e96` |
| `control.rt` | `71fffe69636f2182988df89f30885f81061ffefffd41a0d964669a11439852fb` |
| `pipe_test.py` | `4c6742b4fdb139958520b81f456c812b7c518b4a5a6850914a7a84e979de46a9` |
| `used_result.rt` | `e2bb5c2bf0deed70aa273cfd4116574b1b63420d929467cdc67ac172af604737` |
| `multicall.rt` | `5ce52464d6de11584302411a56ae97a7eada4533f72c1ea1e43355d934d241dc` |
