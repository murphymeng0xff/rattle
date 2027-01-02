# Immediate Darwin close result on macOS arm64

Base: `eugenebokhan/rattle@53d89015f567d8f652be34c47e122b1d49bf63b3`.
Apply `split.patch` first to restructure the checker's recursion, then
`close.patch` to verify two instructions together in `Lib.antt`. The second
patch depends on the first. Both close replies are still checked. Only an
immediately following `sxtw x20, w0` (`0x93407c14`) at an aligned, in-bounds,
non-epilogue PC with X20 allowed takes the two-step path. It spends two fuel
units and records one exchange. Only W0 determines X20 (zero or all ones);
X0 remains unknown. Other sequences retain the one-step path.

## Offline reproduction

On Apple Silicon with Apple command-line tools and Python 3, start in this
directory. Export `INPUTS` (a static, Git-free [retained tree](../SINGLE_SAMPLE_INPUTS.md)
including `multicall.rt`), `OUTPUT` (a fresh path disjoint from the inputs
and checkout) and `ANTT` (the absolute path to the prebuilt arm64 executable).
Use the original Scalar for this run. The hashes below pin the tested tool
and outputs; a toolchain difference may stop the run before execution.

```sh
python3 -IB - <<'PY'
from hashlib import sha256
import json, os, shutil, subprocess, sys
from pathlib import Path

here = Path.cwd()
work = Path(os.environ['OUTPUT']).resolve()
antt = os.environ['ANTT']
apple = work / 'rattle/bootstrap/apple'

def pin(path, expected):
    actual = sha256(Path(path).read_bytes()).hexdigest()
    if actual != expected:
        raise SystemExit(f'{path}: unexpected SHA-256 {actual}')

def run(*args, cwd=work):
    result = subprocess.run(args, cwd=cwd, capture_output=True)
    if result.returncode:
        raise SystemExit(f'{args}: {result.returncode}: {result.stderr[-1500:]}')
    return result.stdout, result.stderr

shutil.copytree(os.environ['INPUTS'], work, symlinks=True)
if any(work.rglob('.git')):
    raise SystemExit('expected Git-free inputs')
out, _ = run(sys.executable, '-IB', here.parent / 'verify_single_sample_inputs.py',
             here.parent / 'single_sample_inputs.json', work)
if json.loads(out) != dict(accepted=True, entries=1201, git_used=False, profile='retained'):
    raise SystemExit(out)
print(out.decode().strip(), flush=True)
for name, digest in [
    ('split.patch', '4641d4a8eb7e15b1876a95d5bee2df91b1acc7265c601a04018b15b80fa31cad'),
    ('close.patch', '0d118c57c1a7f382ce348378b05ca1136b872d7cbd3b3d0c716cbf48bb8a8f6d'),
]:
    pin(here / name, digest)
    run('patch', '-p1', '-F0', '-i', here / name)
pin(apple / 'src/Lib.antt', '0c7f4cf35cb74f77f329a529c0cdca1fc86e81691a0de324dc364be95f3d601e')
print('Lib.antt verified', flush=True)
pin(antt, 'b7a73b94d5dd96b2aef021092d3eb9855abfb1c9b5c7dd6464d2ac56ea910be6')
_, report = run(antt, 'check', '--no-cache', 'src', cwd=apple)
if (b'8 module(s), 738 declaration(s) admitted, 0 not' not in report
        or report.count(b'0 rejected, 0 with holes') != 8):
    raise SystemExit(report[-1500:])
print('8 modules, 738 declarations checked', flush=True)
for source in ('close.rt', 'error.rt', 'ref.c'):
    shutil.copyfile(here / source, work / source)
run('clang', '-arch', 'arm64', '-Wall', '-Werror', 'ref.c', '-o', 'ref')
if b'Mach-O 64-bit executable arm64' not in run('file', 'ref')[0]:
    raise SystemExit('unexpected C target')
for args, expected in [((), b'close(1)=0 errno=0\n'), (('bad',), b'close(2147483647)=-1 errno=9\n')]:
    if run('./ref', *args) != (b'', expected):
        raise SystemExit('C result mismatch')
    print(expected.decode().strip(), flush=True)
for name, digest, expected in [
    ('close', '40613f8cec13c1e641a55b3480b8916732cfaf956054adfc8afdca8168d6fe0a', b''),
    ('error', 'ebd7bfd874f97783f22028f846a22719858da1d287b8e4555eca41b81dc87f4b', b''),
    ('multicall', 'd0f0fd11566efff2880cf6c57896b1ef7e7bb9b6dab0564cb15261f27e1cc0ee', b'ABCD\n'),
]:
    _, report = run('/bin/bash', 'rattle/bootstrap/apple/build.sh', 'macos', name + '.rt', name)
    if b'3 declaration(s) admitted, 0 rejected, 0 with holes' not in report:
        raise SystemExit(report[-1500:])
    if b'Mach-O 64-bit executable arm64' not in run('file', name)[0]:
        raise SystemExit(name)
    pin(work / name, digest)
    if run('./' + name) != (expected, b''):
        raise SystemExit(name + ': output mismatch')
    print(name, 'exit 0, stdout:', repr(expected), flush=True)
PY
```

Each child gets a fresh stdout pipe. `close.rt` and `error.rt` return status
zero only for close results 0 and -1 respectively. The C reference also checks
`EBADF` for the invalid descriptor. `multicall` must emit exactly `414243440a`
in hex. The build uses the original Mach-O verification and project native
extensions (`nat`, `char`, `string`).

## Combining with discarded results

For a separate discarded-result regression, repeat admission and the two
patches on a fresh copy. Then apply `patch -p1 -F0 -i "$MACOS/close-unused.patch"`
from that copy's root, with `MACOS` the absolute path to this directory's
parent. This third patch targets only the original `Scalar.antt` (Git blob
`d2f5c8fba7a6b12c31653c050e4762657a3235ca`); require patched SHA-256
`2edbf0e8bbd48b5f76b7a1f547a394d9d0edcbb01fb401680610013b08c2621a`.
Recheck the combined tree before building (739 declarations rather than 738).
The [standalone discarded-result reproduction](../close_unused/README.md)
uses its own baseline. Do not mix in older Scalar versions or `storage.patch`.
