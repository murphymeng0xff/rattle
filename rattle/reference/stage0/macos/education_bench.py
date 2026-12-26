"""Emit only the education export, exhaust byte pairs, then time native calls."""

import hashlib
import os
from pathlib import Path
import subprocess as sp
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test as pipeline


def main():
    if len(sys.argv) != 3:
        raise SystemExit('usage: education_bench.py ANTT NEW_OUTPUT_DIRECTORY')
    source = Path(__file__).resolve().parent
    output = Path(sys.argv[2]).resolve()
    pipeline.check_lid()
    sp.run([sys.executable, '-I', '-B', str(source / 'test.py'),
            '--emit-education', sys.argv[1], str(output)], check=True, timeout=240)
    os.environ['TMPDIR'] = str(output)
    directory = output / 'education'
    pipeline.run(directory, 'bench-link', ['/usr/bin/clang', '-arch', 'arm64',
                 '-O2', '-fno-lto', str(source / 'education_bench.c'),
                 str(source / 'education_reference.c'), 'generated.s', '-o', 'bench'],
                 timeout=30)
    fmt = pipeline.run(directory, 'bench-format', ['/usr/bin/file', 'bench'])
    pipeline.require('Mach-O 64-bit executable arm64' in fmt, 'wrong format')
    symbols = pipeline.run(directory, 'bench-symbols', ['/usr/bin/nm', '-n', 'bench'])
    for symbol in ('_education', '_education_c', '_batch'):
        pipeline.require(symbol in symbols, 'missing ' + symbol)
    pipeline.run(directory, 'bench-code', ['/usr/bin/otool', '-tvV', 'bench'])
    pipeline.run(directory, 'bench-clang', ['/usr/bin/clang', '--version'])
    before = hashlib.sha256((directory / 'bench').read_bytes()).hexdigest()
    text = pipeline.run(directory, 'bench-results',
                        ['/usr/bin/arch', '-arm64', './bench'], timeout=30)
    pipeline.require(before == hashlib.sha256((directory / 'bench').read_bytes()).hexdigest(),
                     'binary changed')
    print('sha256=' + before)
    print(text)


if __name__ == '__main__':
    main()
