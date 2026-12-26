"""Build a runnable text CLI using the retained native Rattle export and Replay."""
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from education_swift import run_host

if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: education_cli.py VALIDATED_GENERATED_ASSEMBLY NEW_OUTPUT_DIRECTORY')
    run_host(sys.argv[1], sys.argv[2], 'education_cli.swift',
             'text CLI synthetic checks=3 passed',
             extra_sources=('education_replay.swift',),
             swift_flags=('-parse-as-library', '-DCONCURRENT_REPLAY'),
             host_args=('--self-test',))
