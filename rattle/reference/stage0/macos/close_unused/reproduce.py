#!/usr/bin/env python3
"""Admit clean inputs, apply only close-unused.patch, then reproduce four cases."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import shutil
import signal
import subprocess as sp
import sys
import time

HERE = Path(__file__).resolve().parent
RELEASE = HERE.parent
SCALAR = 'rattle/bootstrap/apple/src/Scalar.antt'
COMMIT = '53d89015f567d8f652be34c47e122b1d49bf63b3'
ORIGINAL_BLOB = 'd2f5c8fba7a6b12c31653c050e4762657a3235ca'
CANDIDATE = '2edbf0e8bbd48b5f76b7a1f547a394d9d0edcbb01fb401680610013b08c2621a'
ANTT_HASH = 'b7a73b94d5dd96b2aef021092d3eb9855abfb1c9b5c7dd6464d2ac56ea910be6'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', type=Path, help='static retained input tree')
    parser.add_argument('output', type=Path, help='new, dedicated output directory')
    parser.add_argument('--antt', type=Path, help='previously built ARM64 AnTT executable')
    parser.add_argument('--prepare-only', action='store_true', help='admit and patch, without compiling')
    args = parser.parse_args()
    if not __debug__:
        parser.error('assertions must be enabled')
    inputs, output = args.inputs.resolve(), args.output.resolve()
    if output == inputs or inputs in output.parents or output in inputs.parents:
        parser.error('input and output must be disjoint')
    if not args.prepare_only and args.antt is None:
        parser.error('--antt is required for builds')
    antt = args.antt.resolve() if args.antt is not None else None
    if antt is not None:
        assert sha(antt) == ANTT_HASH, 'AnTT executable hash differs'
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 << 20, 32 << 20))
    manifest = json.loads((RELEASE / 'single_sample_inputs.json').read_text())
    assert manifest['commit'] == COMMIT and len(manifest['entries']) == 1201
    output.mkdir()
    start = time.monotonic()

    def guard():
        lid = re.findall(rb'"AppleClamshellState" = (\w+)', sp.check_output(
            ['/usr/sbin/ioreg', '-r', '-k', 'AppleClamshellState', '-d', '1'], timeout=3))
        fs = os.statvfs(output)
        used = int(sp.check_output(['/usr/bin/du', '-sk', str(output)], timeout=3).split()[0]) * 1024
        assert lid == [b'No'] and fs.f_bavail * fs.f_frsize >= 10 << 30
        assert used < 200 << 20 and time.monotonic() - start < 1200

    def run(case, label, command, cwd, env, required=True):
        guard()
        with (case / (label + '.stdout')).open('wb') as so, (case / (label + '.stderr')).open('wb') as se:
            process = sp.Popen(command, cwd=cwd, env=env, stdout=so, stderr=se, start_new_session=True)
            try:
                while process.poll() is None:
                    time.sleep(.5)
                    guard()
            finally:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
        if required:
            assert process.returncode == 0, (label, process.returncode)
        return process.returncode

    for name in ('control', 'positive', 'used_result', 'abcd'):
        guard()
        case = output / name
        case.mkdir()
        work = case / 'work'
        work.mkdir()
        for entry in manifest['entries']:
            relative = entry['path']
            assert not relative.startswith('/') and '..' not in Path(relative).parts
            source, target = inputs / relative, work / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if entry['retained']['kind'] == 'symlink':
                target.symlink_to(os.readlink(source))
            else:
                shutil.copyfile(source, target)
                target.chmod(source.stat().st_mode & 0o777)
        assert not (work / '.git').exists()
        env = dict(PATH='/usr/bin:/bin:/usr/sbin:/sbin', HOME=str(work), TMPDIR=str(work),
                   RAYON_NUM_THREADS='1', GIT_ALLOW_PROTOCOL='none', GIT_NO_LAZY_FETCH='1',
                   PYTHONDONTWRITEBYTECODE='1', CLANG_MODULE_CACHE_PATH=str(work / 'cache'))
        if antt is not None:
            env['ANTT'] = str(antt)
        assert not any(c in str(work) for c in ('"', '\\', '\n'))
        profile = ('(version 1)(allow default)(deny network*)(deny file-write*)'
                   f'(allow file-write* (subpath "{work}") (literal "/dev/null"))')
        (case / 'sandbox.sb').write_text(profile + '\n')
        sandbox = ['/usr/bin/sandbox-exec', '-p', profile]
        probe = ('import socket,errno; s=socket.socket();\n'
                 'try: s.connect(("127.0.0.1",9))\n'
                 'except OSError as e: print("errno",e.errno); assert e.errno==errno.EPERM\n'
                 'else: raise AssertionError("network unexpectedly allowed")')
        run(case, 'network-errno', sandbox + [sys.executable, '-B', '-c', probe], work, env)
        run(case, 'admission', sandbox + [sys.executable, '-B', str(RELEASE / 'verify_single_sample_inputs.py'),
            str(RELEASE / 'single_sample_inputs.json'), str(work), '--profile', 'retained'], work, env)
        assert json.loads((case / 'admission.stdout').read_text()) == dict(
            accepted=True, entries=1201, profile='retained', git_used=False)
        original = (work / SCALAR).read_bytes()
        assert hashlib.sha1(b'blob ' + str(len(original)).encode() + b'\0' + original).hexdigest() == ORIGINAL_BLOB
        patch = ['/usr/bin/patch', '--batch', '-p1', '-i', str(RELEASE / 'close-unused.patch')]
        run(case, 'patch-check', sandbox + patch + ['--dry-run'], work, env)
        run(case, 'patch', sandbox + patch, work, env)
        assert sha(work / SCALAR) == CANDIDATE
        fixture = HERE / ('multicall.rt' if name == 'abcd' else name + '.rt')
        if name == 'abcd':
            assert fixture.read_bytes() == (work / 'multicall.rt').read_bytes()
        source_name = 'multicall.rt' if name == 'abcd' else 'close.rt'
        if name != 'abcd':
            shutil.copyfile(fixture, work / source_name)
        if args.prepare_only:
            continue
        build = run(case, 'rattle-build', sandbox + ['/bin/bash', 'rattle/bootstrap/apple/build.sh',
                    'macos', source_name, 'close-test'], work, env, required=False)
        log = (case / 'rattle-build.stderr').read_text()
        result = dict(build_exit=build)
        if name == 'used_result':
            assert build == 1 and '2 declaration(s) admitted, 1 rejected, 0 with holes' in log
            assert 'compiled' in log and 'false' in log and 'true' in log
            assert not (work / 'close-test').exists()
        else:
            assert build == 0 and '3 declaration(s) admitted, 0 rejected, 0 with holes' in log
            run(case, 'rattle-file', sandbox + ['/usr/bin/file', 'close-test'], work, env)
            assert 'Mach-O 64-bit executable arm64' in (case / 'rattle-file.stdout').read_text()
            run(case, 'disassembly', sandbox + ['/usr/bin/otool', '-tvV', 'close-test'], work, env)
            result['rattle_sha256'] = sha(work / 'close-test')
            if name == 'abcd':
                run(case, 'execute', sandbox + ['./close-test'], work, env)
                assert (case / 'execute.stdout').read_bytes() == b'ABCD\n'
        (case / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    shutil.copyfile(HERE / 'pipe_test.py', output / 'pipe_test.py')
    if not args.prepare_only:
        run(output, 'pipe-test', [sys.executable, '-B', str(output / 'pipe_test.py')], output,
            dict(PATH='/usr/bin:/bin:/usr/sbin:/sbin', PYTHONDONTWRITEBYTECODE='1'))
    guard()
    print('Prepared four admitted, independently patched cases.' if args.prepare_only else
          'Verified control, live-process stdout EOF, used-result rejection, and ABCD regression.')


if __name__ == '__main__':
    main()
