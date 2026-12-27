"""Opt-in synthetic grade-fit composition using the existing native host runner."""
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from education_swift import run_host

if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: education_grade.py APPROVAL_GRADE_ASSEMBLY NEW_OUTPUT')
    run_host(sys.argv[1], sys.argv[2], 'education_grade.swift',
             'synthetic grade checks=1311 passed',
             extra_sources=('education_cli.swift', 'education_replay.swift', 'education_approval.swift'),
             swift_flags=('-parse-as-library', '-DAPPROVAL_DEMO', '-DAPPROVAL_WEB',
                          '-DCONCURRENT_REPLAY', '-DNATIVE_REPLAY', '-DNATIVE_APPROVAL',
                          '-Xcc', '-DNATIVE_REPLAY', '-Xcc', '-DNATIVE_APPROVAL',
                          '-Xcc', '-DNATIVE_GRADE'),
             extra_exports=('replay_matches', 'approval_permit', 'approval_grade_permit'))
