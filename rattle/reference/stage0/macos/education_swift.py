"""Link a Swift host to previously validated education export assembly."""

import hashlib
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test as pipeline


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_host(assembly, output, host='education_swift.swift',
             expected='same-process cases=6 passed', extra_sources=(), swift_flags=()):
    assembly = Path(assembly).resolve()
    output = Path(output).resolve()
    source = Path(__file__).resolve().parent
    pipeline.check_lid()
    assembly_hash = sha256(assembly)
    output.mkdir()  # Refuse to overwrite previous evidence.
    os.environ['TMPDIR'] = str(output)
    pipeline.run(output, 'swift-version', ['/usr/bin/xcrun', 'swiftc', '--version'])
    # Assemble the existing export unchanged; do not invoke AnTT or regenerate it.
    pipeline.run(output, 'assemble', ['/usr/bin/clang', '-arch', 'arm64', '-c',
                 str(assembly), '-o', 'education.o'], timeout=30)
    fmt = pipeline.run(output, 'object-format', ['/usr/bin/file', 'education.o'])
    pipeline.require('Mach-O 64-bit object arm64' in fmt, 'wrong object format')
    pipeline.run(output, 'swift-link', ['/usr/bin/xcrun', 'swiftc',
                 *swift_flags,
                 '-module-cache-path', str(output / 'module-cache'),
                 '-import-objc-header', str(source / 'education.h'),
                 str(source / host), *(str(source / name) for name in extra_sources),
                 'education.o',
                 '-o', 'education-swift'], timeout=90)
    fmt = pipeline.run(output, 'host-format', ['/usr/bin/file', 'education-swift'])
    pipeline.require('Mach-O 64-bit executable arm64' in fmt, 'wrong host format')
    symbols = pipeline.run(output, 'host-symbols', ['/usr/bin/nm', '-n', 'education-swift'])
    pipeline.require(' T _education' in symbols, 'missing linked education definition')
    code = pipeline.run(output, 'host-code', ['/usr/bin/otool', '-tvV', 'education-swift'])
    pipeline.require('\tbl\t_education' in code, 'missing direct call to education')
    before = sha256(output / 'education-swift')
    text = pipeline.run(output, 'host-results',
                        ['/usr/bin/arch', '-arm64', './education-swift'])
    pipeline.require(text.endswith(expected), 'incomplete results')
    pipeline.require(before == sha256(output / 'education-swift'), 'host changed')
    pipeline.require(assembly_hash == sha256(assembly), 'input assembly changed')
    evidence = {'assembly_sha256': assembly_hash,
                'object_sha256': sha256(output / 'education.o'),
                'host_sha256': before, 'results': text.splitlines()}
    (output / 'summary.json').write_text(json.dumps(evidence, indent=2) + '\n')
    print(json.dumps(evidence, indent=2))


def main():
    if len(sys.argv) != 3:
        raise SystemExit('usage: education_swift.py VALIDATED_GENERATED_ASSEMBLY NEW_OUTPUT_DIRECTORY')
    run_host(sys.argv[1], sys.argv[2])


if __name__ == '__main__':
    main()
