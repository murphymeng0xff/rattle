# Offline single-sample input admission

`single_sample_inputs.json` pins 1,201 static inputs for one multicall sample to
source commit `53d89015f567d8f652be34c47e122b1d49bf63b3`: 1,200 non-generated
entries, including 210 symbolic links, and one generated `multicall.rt` entry.
The generated entry records the fixed `check.sh` Git blob and sample hashes.
This is a conservative input inventory, not a minimal dependency closure or
general object library. The AnTT executable is excluded. Admission establishes
input integrity, not the provenance of a historical execution.

With Python 3 available, from this directory:

```sh
./verify_single_sample_inputs.py single_sample_inputs.json /path/to/inputs
./verify_single_sample_inputs.py single_sample_inputs.json /path/to/inputs --profile upstream
```

Both relative and absolute user-selected paths are supported. The verifier uses
only the Python standard library, without Git, network access, builds, or input
execution. Keep the manifest trusted and inputs static during verification.

The default `retained` profile checks the recorded retained file modes. The
`upstream` profile checks upstream executable bits for non-generated entries.
Their sole recorded mode difference is `rattle/bootstrap/apple/build.sh`:
retained `100644`, upstream `100755`, with identical content. An unchanged
retained input tree therefore fails upstream admission at that exact entry;
an independent copy with upstream executable bits passes.

The verifier checks regular-file bytes and executable classification, symbolic
link type and raw target bytes, and rejects additional non-directory inputs.
It rejects unsafe relative entry paths and symlink parents beneath the input
root; empty directories, full POSIX permissions, ACLs, and extended attributes
are outside the inventory. Files, links, and generated source are not shipped
with this manifest. Independent acceptance checked all inputs and source
evidence, both mode profiles, and rejection of file/link type substitution,
content changes, link-target changes, and additional inputs.

## One macOS arm64 rebuild after admission

The published manifest, verifier, and instructions at
`murphymeng0xff/rattle@991129cb0759e1b24a9fe3df81abbc1dc5eb2b7f` matched
the retained copies byte for byte. A clean directory without Git metadata
received only the 1,201 listed inputs, preserving symlink targets and retained
executable bits. No build products or caches were copied.

The network probe, verifier, build, and sample all ran under the same sandbox
policy. It denied network access and restricted writes to the work directory
except for the null device. A loopback connection failed with `EPERM`.
The build started only after the published verifier ran with `--profile retained`,
accepted exactly 1,201 entries, reported `git_used: false`, and exited 0.

With `ANTT` explicitly set to an existing Mach-O arm64 executable, the command
`bash rattle/bootstrap/apple/build.sh macos multicall.rt macos-multicall`
exited 0 in 42.457 seconds. The resulting Mach-O 64-bit arm64 executable wrote
exactly `41 42 43 44 0a` to stdout and exited 0. These observations cover one
sample and one build. The run did not test whether AnTT itself can be
reproduced from source.
