"""Replay synthetic events using the existing same-process Swift/Rattle bridge."""

from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from education_swift import run_host

if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: education_replay.py VALIDATED_GENERATED_ASSEMBLY NEW_OUTPUT_DIRECTORY')
    run_host(sys.argv[1], sys.argv[2], 'education_replay.swift',
             'synthetic replay checks=18 passed', swift_flags=('-parse-as-library',))
