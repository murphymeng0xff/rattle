"""Generate once and test a synthetic policy through one arm64 Mach-O."""

import hashlib
import json
import os
from pathlib import Path
import subprocess as sp
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test as pipeline


def main():
    if len(sys.argv) != 3:
        raise SystemExit('usage: education_test.py ANTT NEW_OUTPUT_DIRECTORY')
    source = Path(__file__).resolve().parent
    output = Path(sys.argv[2]).resolve()
    pipeline.check_lid()
    # The existing emitter creates output exclusively and checks the lid per step.
    sp.run([sys.executable, '-I', str(source / 'test.py'), '--emit-education',
            sys.argv[1], str(output)], check=True, timeout=240)
    os.environ['TMPDIR'] = str(output)
    directory = output / 'education'
    pipeline.run(directory, 'link', ['/usr/bin/clang', '-arch', 'arm64',
                 str(source / 'education_caller.c'), 'generated.s', '-o', 'main'], timeout=30)
    fmt = pipeline.run(directory, 'format', ['/usr/bin/file', 'main'])
    pipeline.require('Mach-O 64-bit executable arm64' in fmt, 'wrong format')
    symbols = pipeline.run(directory, 'symbols', ['/usr/bin/nm', '-n', 'main'])
    pipeline.require(' T _education' in symbols and ' T _main' in symbols, 'missing exports')
    pipeline.run(directory, 'code', ['/usr/bin/otool', '-tvV', 'main'])
    executable = directory / 'main'
    digest = hashlib.sha256(executable.read_bytes()).hexdigest()
    cases = [
        ('youtube-educational', bytes([7, 1]), 0),
        ('youtube-non-educational', bytes([7, 2]), 1),
        ('youtube-pending', bytes([7, 0]), 3),
        ('youtube-unsupported', bytes([7, 3]), 4),
        ('youtube-purpose-max', bytes([7, 255]), 4),
        ('other-educational', bytes([9, 1]), 2),
        ('other-non-educational', bytes([9, 2]), 2),
        ('other-pending', bytes([9, 0]), 2),
        ('other-unsupported', bytes([9, 255]), 2),
        ('app-min', bytes([0, 1]), 2),
        ('app-max', bytes([255, 2]), 2),
        ('ascii-not-id', b'71', 2),
        ('empty', b'', 5),
        ('missing-purpose', bytes([7]), 5),
        ('extra-byte', bytes([7, 1, 0]), 5),
        ('newline', bytes([7, 1, 10]), 5),
    ]
    results = []
    for name, data, expected in cases:
        pipeline.check_lid()
        proc = sp.run(['/usr/bin/arch', '-arm64', str(executable)], input=data,
                      capture_output=True, timeout=5)
        record = dict(name=name, input=list(data), expected=expected, actual=proc.returncode,
                      stdout=proc.stdout.hex(), stderr=proc.stderr.hex())
        results.append(record)
        print(name, proc.returncode, flush=True)
        pipeline.require(proc.returncode == expected and not proc.stdout and not proc.stderr,
                         f'matrix mismatch: {record}')
    pipeline.require(hashlib.sha256(executable.read_bytes()).hexdigest() == digest,
                     'executable changed during matrix')
    (directory / 'matrix.json').write_text(json.dumps(dict(sha256=digest, cases=results), indent=2) + '\n')
    pipeline.check_lid()


if __name__ == '__main__':
    main()
