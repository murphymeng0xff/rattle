"""Actual local preflight acceptance; does not run AnTT or build anything."""

import json
from pathlib import Path
import subprocess as sp
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test as pipeline


def main():
    if len(sys.argv) != 3:
        raise SystemExit('usage: preflight_test.py EXISTING_ANTT NEW_SCRATCH_EVIDENCE_DIRECTORY')
    antt = Path(sys.argv[1]).resolve(strict=True)
    evidence = Path(sys.argv[2]).absolute()
    pipeline.check_lid()
    evidence.mkdir(mode=0o700)
    script = Path(__file__).with_name('preflight.py')
    output = evidence / 'uncreated-build'

    def run(name, binary, destination, expected, diagnostic=None):
        result = sp.run([sys.executable, '-I', '-B', str(script), str(binary), str(destination)],
                        capture_output=True, text=True, timeout=180)
        (evidence / (name + '.out')).write_text(result.stdout)
        (evidence / (name + '.err')).write_text(result.stderr)
        (evidence / (name + '.exit')).write_text(str(result.returncode) + '\n')
        pipeline.require(result.returncode == expected, f'{name}: unexpected exit {result.returncode}')
        report = json.loads(result.stdout)
        pipeline.require(report['ready_for_attempt'] == (expected == 0), name + ': wrong readiness')
        pipeline.require(bool(report['unverified']), name + ': missing evidence boundaries')
        if diagnostic:
            pipeline.require(any(diagnostic in row['detail'] for row in report['failures']),
                             name + ': missing explicit diagnostic')
        pipeline.require(not output.exists(), name + ': preflight created build output')
        return report

    normal = run('normal', antt, output, 0)
    checkout = next(row for row in normal['verified'] if row['check'].startswith('git checkout'))
    pipeline.require(checkout['detail']['git_entry'] == 'file', 'acceptance requires a real worktree')
    run('missing-antt', evidence / 'absent-antt', output, 1, 'missing required file')
    dangling = evidence / 'dangling-antt'
    dangling.symlink_to(evidence / 'absent-antt')
    run('dangling-antt', dangling, output, 1, 'dangling symlink')
    occupied = evidence / 'existing-build'
    occupied.mkdir()
    sentinel = occupied / 'keep.txt'
    sentinel.write_text('preserve\n')
    run('occupied-output', antt, occupied, 1, 'output already exists')
    pipeline.require(sentinel.read_text() == 'preserve\n', 'existing output changed')
    pipeline.check_lid()
    print('preflight cases=4 passed; build output absent; occupied output preserved')


if __name__ == '__main__':
    main()
