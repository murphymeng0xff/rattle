"""Read-only, explicit offline prerequisites for Stage 0 and its Swift bridge."""

import argparse
import json
import os
from pathlib import Path
import subprocess as sp
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test as pipeline
from education_swift import sha256


UNVERIFIED = [
    'AnTT source provenance, CLI compatibility and evaluation: binary is not executed',
    'Compilation, linking, execution, proof checking and correctness',
    'Availability or validity of previously generated assembly for the Swift bridge',
    'Snapshot symlink targets and AnTT mount resolution: archives preserve links without following them',
    'Other build modes and files outside the explicitly listed local inputs',
    'Future output creation, free-space sufficiency and changes after this check',
]


def command(args, env):
    pipeline.check_lid()
    result = sp.run(args, capture_output=True, text=True, timeout=60, env=env)
    pipeline.check_lid()
    pipeline.require(result.returncode == 0,
                     f'{args[0]} exited {result.returncode}: {result.stderr.strip()}')
    return result.stdout.strip()


def regular_file(path, *, executable=False):
    pipeline.require(not (path.is_symlink() and not path.exists()),
                     f'dangling symlink: {path}')
    pipeline.require(path.is_file(), f'missing required file: {path}')
    if executable:
        pipeline.require(os.access(path, os.X_OK), f'not executable: {path}')


def inspect(antt, output):
    verified = []
    failures = []
    env = dict(os.environ, GIT_NO_LAZY_FETCH='1', GIT_NO_REPLACE_OBJECTS='1',
               GIT_OPTIONAL_LOCKS='0', GIT_TERMINAL_PROMPT='0')
    for key in list(env):
        if key.startswith('DYLD_'):
            del env[key]

    def check(name, action):
        try:
            detail = action()
            verified.append({'check': name, 'detail': detail})
        except (OSError, RuntimeError, sp.SubprocessError) as error:
            failures.append({'check': name, 'detail': str(error)})

    def host():
        pipeline.check_lid()
        pipeline.require(sys.platform == 'darwin', 'requires macOS')
        arch = command(['/usr/bin/uname', '-m'], env)
        pipeline.require(arch == 'arm64', f'requires native arm64 host, got {arch}')
        pipeline.require(sys.version_info >= (3, 9), 'requires Python 3.9+')
        return {'lid': 'No', 'architecture': arch, 'python': sys.version.split()[0]}

    check('host', host)
    # A closed/unknown lid must stop all subsequent probes.
    if failures:
        return {'verified': verified, 'failures': failures, 'unverified': UNVERIFIED}

    repo = pipeline.REPO

    def checkout():
        root = command(['/usr/bin/git', '--no-lazy-fetch', '--no-replace-objects',
                        '-C', str(repo), 'rev-parse', '--show-toplevel'], env)
        pipeline.require(Path(root).resolve() == repo, f'unexpected checkout root: {root}')
        return {'root': root, 'git_entry': 'file' if (repo / '.git').is_file() else 'directory',
                'git_version': command(['/usr/bin/git', '--version'], env)}

    check('git checkout (including worktrees)', checkout)
    for name, revision in (('BASE', pipeline.BASE), ('APPLE', pipeline.APPLE)):
        def archive(revision=revision):
            command(['/usr/bin/git', '--no-lazy-fetch', '--no-replace-objects',
                     '-C', str(repo), 'archive', '--output=/dev/null', revision], env)
            return {'revision': revision, 'scope': 'complete snapshot archive; no extraction'}
        check(name + ' offline objects', archive)

    def checker():
        regular_file(antt, executable=True)
        resolved = antt.resolve(strict=True)
        fmt = command(['/usr/bin/file', '-b', str(resolved)], env)
        pipeline.require('Mach-O 64-bit executable arm64' in fmt,
                         f'AnTT must be a native arm64 Mach-O executable: {fmt}')
        return {'path': str(resolved), 'format': fmt, 'sha256': sha256(resolved),
                'executed': False}

    check('explicit existing AnTT', checker)

    def tools():
        # Resolve installed developer tools before invoking them directly. Avoid
        # package managers, rustup shims, xcrun discovery and install prompts.
        developer = Path(command(['/usr/bin/xcode-select', '-p'], env))
        versions = {}
        for name, expected in (('clang', 'Apple clang'), ('swiftc', 'Apple Swift')):
            tool = developer / 'usr/bin' / name
            regular_file(tool, executable=True)
            text = command([str(tool), '--version'], env)
            pipeline.require(expected in text, f'expected {expected}: {text}')
            versions[name] = text
        required = ('clang', 'xcrun', 'file', 'nm', 'otool', 'arch', 'tar', 'git')
        for name in required:
            regular_file(Path('/usr/bin') / name, executable=True)
        return {'developer_directory': str(developer), 'versions': versions,
                'driver_tool_paths_exist': list(required),
                'driver_wrappers_executed': False}

    check('existing Apple tools', tools)

    def inputs():
        source = Path(__file__).resolve().parent
        # Only inputs for the default generator and education_swift.py bridge;
        # do not infer damage from unrelated missing files in a large checkout.
        names = ('test.py', 'storage.patch', 'education_swift.py',
                 'education_swift.swift', 'education.h')
        for name in names:
            path = source / name
            regular_file(path)
            pipeline.require(b'\r' not in path.read_bytes(),
                             f'carriage return in required text input: {path}')
        return {'files': list(names), 'line_endings': 'full bytes of listed files, not repository-wide',
                'symlinks': 'resolved only for listed required files and explicit tool/binary paths'}

    check('required local inputs', inputs)

    def destination():
        pipeline.require(not os.path.lexists(output), f'output already exists: {output}')
        parent = output.parent.resolve(strict=True)
        pipeline.require(parent.is_dir(), f'output parent is not a directory: {parent}')
        pipeline.require(os.access(parent, os.W_OK | os.X_OK),
                         f'output parent not writable/searchable: {parent}')
        resolved = parent / output.name
        pipeline.require(repo != resolved and repo not in resolved.parents,
                         f'choose an authorized scratch output outside the checkout: {resolved}')
        return {'path': str(resolved), 'parent_exists': True, 'created': False,
                'access_check': 'permissions only; no write probe'}

    check('fresh output path', destination)
    pipeline.check_lid()
    return {'verified': verified, 'failures': failures, 'unverified': UNVERIFIED}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('antt', type=Path, help='explicit existing native AnTT executable')
    parser.add_argument('output', type=Path, help='new build output path under authorized scratch')
    args = parser.parse_args()
    try:
        report = inspect(args.antt.absolute(), args.output.absolute())
    except (OSError, RuntimeError, sp.SubprocessError) as error:
        report = {'verified': [], 'failures': [{'check': 'preflight interrupted', 'detail': str(error)}],
                  'unverified': UNVERIFIED}
    report['ready_for_attempt'] = not report['failures']
    print(json.dumps(report, indent=2))
    return 0 if report['ready_for_attempt'] else 1


if __name__ == '__main__':
    sys.exit(main())
