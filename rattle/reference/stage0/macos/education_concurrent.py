"""Controlled concurrent synthetic replay; reuse the validated native export."""
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from education_swift import run_host

if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: education_concurrent.py VALIDATED_GENERATED_ASSEMBLY NEW_OUTPUT_DIRECTORY')
    run_host(sys.argv[1], sys.argv[2], 'education_concurrent.swift',
             'controlled concurrent scenarios=8 rounds=64 passed',
             extra_sources=('education_replay.swift',),
             swift_flags=('-swift-version', '6', '-strict-concurrency=complete',
                          '-parse-as-library', '-D', 'CONCURRENT_REPLAY'))
