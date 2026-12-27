"""Link a Swift host to previously validated education export assembly."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test as pipeline


def deployment_target(version):
    if not re.fullmatch(r'[1-9][0-9]\.(0|[1-9][0-9]?)', version) or version.startswith('10.'):
        raise argparse.ArgumentTypeError('expected macOS MAJOR.MINOR (11.0 or later, e.g. 13.0)')
    return version


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_host(assembly, output, host='education_swift.swift',
             expected='same-process cases=6 passed', extra_sources=(), swift_flags=(),
             static_library=False, host_args=(), extra_exports=(), target_flags=(),
             module_cache=None):
    assembly = Path(assembly).resolve()
    output = Path(output).resolve()
    source = Path(__file__).resolve().parent
    pipeline.check_lid()
    assembly_hash = sha256(assembly)
    output.mkdir()  # Refuse to overwrite previous evidence.
    os.environ['TMPDIR'] = str(output)
    pipeline.run(output, 'swift-version', ['/usr/bin/xcrun', 'swiftc', '--version'])
    # Assemble the existing export unchanged; do not invoke AnTT or regenerate it.
    clang_target = target_flags or ('-arch', 'arm64')
    pipeline.run(output, 'assemble', ['/usr/bin/clang', *clang_target, '-c',
                 str(assembly), '-o', 'education.o'], timeout=30)
    fmt = pipeline.run(output, 'object-format', ['/usr/bin/file', 'education.o'])
    pipeline.require('Mach-O 64-bit object arm64' in fmt, 'wrong object format')
    link_input = 'education.o'
    if static_library:
        os.environ['ZERO_AR_DATE'] = '1'
        pipeline.run(output, 'archive', ['/usr/bin/xcrun', 'libtool', '-static',
                     '-o', 'libeducation.a', 'education.o'])
        members = pipeline.run(output, 'archive-members',
                               ['/usr/bin/ar', '-t', 'libeducation.a'])
        # Apple ar also lists the archive's linker symbol-table member.
        objects = [name for name in members.splitlines()
                   if name not in ('__.SYMDEF', '__.SYMDEF SORTED')]
        pipeline.require(objects == ['education.o'], 'wrong archive members')
        architecture = pipeline.run(output, 'archive-architecture',
                                    ['/usr/bin/lipo', '-archs', 'libeducation.a'])
        pipeline.require(architecture.strip() == 'arm64', 'wrong archive architecture')
        symbols = pipeline.run(output, 'archive-symbols',
                               ['/usr/bin/nm', '-g', 'libeducation.a'])
        pipeline.require(' T _education' in symbols, 'missing archive education definition')
        undefined = pipeline.run(output, 'object-undefined',
                                 ['/usr/bin/nm', '-u', 'education.o'])
        pipeline.require(not undefined.strip(), 'unexpected object dependencies')
        link_input = 'libeducation.a'
    pipeline.run(output, 'swift-link', ['/usr/bin/xcrun', 'swiftc',
                 *target_flags, *swift_flags,
                 '-module-cache-path', str(module_cache or output / 'module-cache'),
                 '-import-objc-header', str(source / 'education.h'),
                 str(source / host), *(str(source / name) for name in extra_sources),
                 link_input,
                 '-o', 'education-swift'], timeout=90, drain=True)
    fmt = pipeline.run(output, 'host-format', ['/usr/bin/file', 'education-swift'])
    pipeline.require('Mach-O 64-bit executable arm64' in fmt, 'wrong host format')
    symbols = pipeline.run(output, 'host-symbols', ['/usr/bin/nm', '-n', 'education-swift'])
    code = pipeline.run(output, 'host-code', ['/usr/bin/otool', '-tvV', 'education-swift'])
    for name in ('education', *extra_exports):
        pipeline.require(f' T _{name}\n' in symbols + '\n', f'missing linked {name} definition')
        pipeline.require(f'\tbl\t_{name}\n' in code + '\n', f'missing direct call to {name}')
    before = sha256(output / 'education-swift')
    text = pipeline.run(output, 'host-results',
                        ['/usr/bin/arch', '-arm64', './education-swift', *host_args])
    pipeline.require(text.endswith(expected), 'incomplete results')
    pipeline.require(before == sha256(output / 'education-swift'), 'host changed')
    pipeline.require(assembly_hash == sha256(assembly), 'input assembly changed')
    evidence = {'assembly_sha256': assembly_hash,
                'object_sha256': sha256(output / 'education.o'),
                'host_sha256': before, 'results': text.splitlines()}
    if static_library:
        evidence['archive_sha256'] = sha256(output / 'libeducation.a')
    (output / 'summary.json').write_text(json.dumps(evidence, indent=2) + '\n')
    print(json.dumps(evidence, indent=2))


def main():
    if len(sys.argv) != 3:
        raise SystemExit('usage: education_swift.py VALIDATED_GENERATED_ASSEMBLY NEW_OUTPUT_DIRECTORY')
    run_host(sys.argv[1], sys.argv[2])


if __name__ == '__main__':
    main()
