"""Replay synthetic events using the existing same-process Swift/Rattle bridge."""

import argparse
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from education_swift import run_host

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('assembly', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--native-match', action='store_true', help='use both --emit-replay exports')
    args = parser.parse_args()
    flags = ('-parse-as-library',)
    if args.native_match:
        flags += ('-D', 'NATIVE_REPLAY', '-Xcc', '-DNATIVE_REPLAY')
    run_host(args.assembly, args.output, 'education_replay.swift',
             f'synthetic replay checks={23 if args.native_match else 18} passed', swift_flags=flags,
             extra_exports=('replay_matches',) if args.native_match else ())
