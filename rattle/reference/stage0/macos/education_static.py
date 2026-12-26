"""Archive an existing education export and link an independent Swift host."""

from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from education_swift import run_host


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: education_static.py VALIDATED_GENERATED_ASSEMBLY NEW_OUTPUT_DIRECTORY')
    run_host(sys.argv[1], sys.argv[2], static_library=True)
