"""Exercise an offline local Swift package from an independent executable package."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from education_swift import deployment_target, sha256
import test as pipeline


def version_key(version):
    major, minor, *patch = map(int, version.split('.'))
    return major, minor, patch[0] if patch else 0


def minimum_macos(output, tag, path):
    commands = pipeline.run(output, tag, ['/usr/bin/otool', '-l', str(path)])
    # otool reports platform 1 for macOS. Check every object in the archive.
    versions = re.findall(r'cmd LC_BUILD_VERSION\s+cmdsize \d+\s+platform 1\s+'
                          r'minos (\d+\.\d+(?:\.\d+)?)\s', commands + '\n')
    pipeline.require(versions and len(versions) == commands.count('\nLoad command 0\n'),
                     f'{tag}: expected a macOS build version for each Mach-O image')
    return max(versions, key=version_key)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--four-exports', action='store_true', help='also test approval, grade and replay')
    parser.add_argument('--macos-deployment-target', metavar='MAJOR.MINOR', type=deployment_target,
                        default='26.0', help='minimum macOS version for both packages (default: 26.0)')
    parser.add_argument('--configuration', choices=('debug', 'release'), default='debug')
    parser.add_argument('archive', type=Path)
    parser.add_argument('output', type=Path, help='new output directory')
    args = parser.parse_args()
    target = args.macos_deployment_target
    archive = args.archive.resolve()
    output = args.output.resolve()
    source = Path(__file__).resolve().parent
    pipeline.check_lid()
    original_hash = sha256(archive)
    output.mkdir()  # Preserve previous evidence.
    os.environ['TMPDIR'] = str(output)
    package = output / 'Education'
    module = package / 'Sources/CEducation'
    module.mkdir(parents=True)
    shutil.copyfile(source / 'education.h', module / 'education.h')
    (module / 'module.modulemap').write_text(
        'module CEducation [system] {\n'
        '  header "education.h"\n  link "education"\n  export *\n}\n')
    (package / 'lib').mkdir()
    library = package / 'lib/libeducation.a'
    shutil.copyfile(archive, library)
    architecture = pipeline.run(output, 'archive-architecture',
                                ['/usr/bin/lipo', '-archs', str(library)])
    pipeline.require(architecture == 'arm64', 'expected arm64-only archive')
    archive_min = minimum_macos(output, 'archive-build-version', library)
    if version_key(target) < version_key(archive_min):
        parser.error(f'macOS target {target} is below archive minimum {archive_min}')
    (package / 'Package.swift').write_text(f'''// swift-tools-version: 6.0
import PackageDescription
let package = Package(
    name: "Education", platforms: [.macOS("{target}")],
    products: [.library(name: "CEducation", targets: ["CEducation"])],
    targets: [.systemLibrary(name: "CEducation")])
''')
    host = output / 'Host'
    (host / 'Sources/Host').mkdir(parents=True)
    main_swift = 'import CEducation\n' + (source / 'education_swift.swift').read_text()
    exports = ['education']
    if args.four_exports:
        exports.extend(['approval_permit', 'approval_grade_permit', 'replay_matches'])
        main_swift += '''
precondition(approval_permit(1, 1, 1) == 1)
precondition(approval_permit(1, 0, 1) == 0)
precondition(approval_grade_permit(1, 1, 1, 1) == 1)
precondition(approval_grade_permit(1, 1, 1, 255) == 0)
let high: UInt64 = 1 << 63
precondition(replay_matches(high | 3, 5, high | 3, 5) == 1)
precondition(replay_matches(high | 3, 5, 3, 5) == 0)
print("four-export smoke: PASS")
'''
    (host / 'Sources/Host/main.swift').write_text(main_swift)
    (host / 'Package.swift').write_text(f'''// swift-tools-version: 6.0
import PackageDescription
let package = Package(
    name: "Host", platforms: [.macOS("{target}")],
    dependencies: [.package(path: "../Education")],
    targets: [.executableTarget(name: "Host", dependencies: [
        .product(name: "CEducation", package: "Education")])])
''')
    pipeline.run(output, 'swift-version', ['/usr/bin/xcrun', 'swift', '--version'])
    # The module map names the library; the independent consumer supplies -L.
    # No unsafe flags are embedded in the dependency and no remote dependencies exist.
    build = ['/usr/bin/xcrun', 'swift', 'build', '--configuration', args.configuration,
                 '--package-path', str(host), '--scratch-path', str(output / 'build'),
                 '--cache-path', str(output / 'cache'), '--disable-sandbox',
                 '--arch', 'arm64', '-Xlinker', '-L' + str(package / 'lib')]
    if args.four_exports:
        build.extend(['-Xcc', '-DNATIVE_APPROVAL', '-Xcc', '-DNATIVE_GRADE', '-Xcc', '-DNATIVE_REPLAY'])
    pipeline.run(output, 'swiftpm-build', [*build, '-v'], timeout=120)
    bin_path = pipeline.run(output, 'swiftpm-bin-path', [*build, '--show-bin-path'])
    binary = Path(bin_path) / 'Host'
    fmt = pipeline.run(output, 'host-format', ['/usr/bin/file', str(binary)])
    pipeline.require('Mach-O 64-bit executable arm64' in fmt, 'wrong host format')
    host_min = minimum_macos(output, 'host-build-version', binary)
    pipeline.require(version_key(host_min) == version_key(target),
                     f'host minimum macOS {host_min} differs from package target {target}')
    symbols = pipeline.run(output, 'host-symbols', ['/usr/bin/nm', '-n', str(binary)])
    code = pipeline.run(output, 'host-code', ['/usr/bin/otool', '-tvV', str(binary)])
    for name in exports:
        pipeline.require(f' T _{name}\n' in symbols + '\n', f'missing linked {name} definition')
        pipeline.require(f'\tbl\t_{name}\n' in code + '\n', f'missing direct call to {name}')
    build_log = (output / 'swiftpm-build.out').read_text() + (output / 'swiftpm-build.log').read_text()
    pipeline.require('-L' + str(package / 'lib') in build_log and str(module) in build_log,
                     'missing module or archive link evidence')
    binary_hash = sha256(binary)
    text = pipeline.run(output, 'host-results', ['/usr/bin/arch', '-arm64', str(binary)])
    expected = 'same-process cases=6 passed'
    if args.four_exports:
        expected += '\nfour-export smoke: PASS'
    pipeline.require(text.endswith(expected), 'incomplete results')
    pipeline.require(sha256(archive) == sha256(library) == original_hash, 'archive changed')
    pipeline.require(sha256(binary) == binary_hash, 'host changed')
    evidence = {'archive_sha256': original_hash, 'host_sha256': binary_hash,
                'configuration': args.configuration, 'macos_deployment_target': target,
                'archive_minos': archive_min, 'host_minos': host_min,
                'header_sha256': sha256(module / 'education.h'), 'results': text.splitlines()}
    (output / 'summary.json').write_text(json.dumps(evidence, indent=2) + '\n')
    print(json.dumps(evidence, indent=2))


if __name__ == '__main__':
    main()
