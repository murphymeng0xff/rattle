"""Compare synthetic teacher approval using Swift and native Rattle gates."""
import argparse
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from education_swift import run_host
import test as pipeline


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('assembly', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--native-permit', action='store_true',
                        help='require --emit-approval assembly and run the Rattle permit gate')
    args = parser.parse_args()
    assembly, output = args.assembly.resolve(), args.output.resolve()
    pipeline.check_lid()
    output.mkdir()  # Preserve all previous evidence.
    module_cache = output / 'module-cache' if args.native_permit else None
    for native in (False, True):
        flags = ('-parse-as-library', '-DAPPROVAL_DEMO', '-DCONCURRENT_REPLAY')
        if native:
            flags += ('-DNATIVE_REPLAY', '-Xcc', '-DNATIVE_REPLAY')
        exports = ('replay_matches',) if native else ()
        if native and args.native_permit:
            flags += ('-DNATIVE_APPROVAL', '-Xcc', '-DNATIVE_APPROVAL')
            exports += ('approval_permit',)
        run_host(assembly, output / ('native' if native else 'swift'),
                 'education_approval.swift', 'synthetic approval checks=26 passed',
                 extra_sources=('education_cli.swift', 'education_replay.swift'),
                 swift_flags=flags, host_args=('--synthetic-demo',),
                 extra_exports=exports, module_cache=module_cache)
    if args.native_permit:
        text = pipeline.run(output / 'native', 'gate-results',
                            ['/usr/bin/arch', '-arm64', './education-swift', '--gate-checks'])
        pipeline.require(text == 'native approval gate checks=771 passed', text)
    # Exact output comparison includes every gate check and JSON snapshot.
    import json
    results = [json.loads((output / mode / 'summary.json').read_text())['results']
               for mode in ('swift', 'native')]
    pipeline.require(results[0] == results[1], 'native/Swift approval results differ')
    (output / 'comparison.json').write_text(json.dumps(
        {'identical_results': True, 'checks_per_host': 26, 'results': results[0]}, indent=2) + '\n')
    print('native/Swift synthetic approval comparison passed')
