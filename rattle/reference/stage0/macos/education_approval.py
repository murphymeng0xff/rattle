"""Compare synthetic teacher approval using Swift and native Rattle token matching."""
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from education_swift import run_host
import test as pipeline


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: education_approval.py VALIDATED_DUAL_ASSEMBLY NEW_OUTPUT_DIRECTORY')
    assembly, output = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    pipeline.check_lid()
    output.mkdir()  # Preserve all previous evidence.
    for native in (False, True):
        flags = ('-parse-as-library', '-DAPPROVAL_DEMO', '-DCONCURRENT_REPLAY')
        if native:
            flags += ('-DNATIVE_REPLAY', '-Xcc', '-DNATIVE_REPLAY')
        run_host(assembly, output / ('native' if native else 'swift'),
                 'education_approval.swift', 'synthetic approval checks=26 passed',
                 extra_sources=('education_cli.swift', 'education_replay.swift'),
                 swift_flags=flags, host_args=('--synthetic-demo',),
                 extra_exports=('replay_matches',) if native else ())
    # Exact output comparison includes every gate check and JSON snapshot.
    import json
    results = [json.loads((output / mode / 'summary.json').read_text())['results']
               for mode in ('swift', 'native')]
    pipeline.require(results[0] == results[1], 'native/Swift approval results differ')
    (output / 'comparison.json').write_text(json.dumps(
        {'identical_results': True, 'checks_per_host': 26, 'results': results[0]}, indent=2) + '\n')
    print('native/Swift synthetic approval comparison passed')
