#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Run with bash test-input.sh; no compiler or antt required.
set -euo pipefail
export LC_ALL=C
source "$(dirname "$0")/stage0.sh"

tmp=$(mktemp -d)
cd -P "$tmp"
tmp=$PWD
trap 'rm -rf "$tmp"' EXIT
mkdir -p 'cr[ate]/sub' work/pieces
ln -s 'cr[ate]' src
printf 'core src/lib.rt\n' > crates
ln -s crates manifest.link
manifest=$(portable_realpath manifest.link)
[ "$manifest" = "$tmp/crates" ]
ln -s new-output output.link
[ "$(portable_realpath output.link)" = "$tmp/new-output" ]
[ ! -e new-output ]
if portable_realpath missing/output 2>/dev/null; then exit 1; fi

: > src/empty.rt
printf 'caf\303\251' > src/lib.rt
printf '\n\n' > 'src/sub/a[b].rt'
awk 'BEGIN { for (i=0; i<40001; i++) printf "x"; print "; pub const y;" }' > src/long.rt
ln -s missing.rt broken.rt
if portable_piece_realpath broken.rt 2>/dev/null; then exit 1; fi
[ "$(portable_piece_realpath src/lib.rt)" = "$tmp/src/lib.rt" ]
cd work
pieces core src/lib.rt > core.list
sed 's/ *$//' core.list > modules
diff -u - modules <<'EOF'
pieces/core.1.1 empty
pieces/core.2.1
pieces/core.3.1 long
pieces/core.3.2 long
pieces/core.4.1 sub a[b]
EOF
[ ! -s pieces/core.1.1 ]
printf 'caf\303\251\n' | cmp - pieces/core.2.1
[ "$(wc -c < pieces/core.3.1)" -eq 40003 ]
printf 'pub const y;\n' | cmp - pieces/core.3.2
cmp '../src/sub/a[b].rt' pieces/core.4.1

# Exercise exported functions as in each(), allowing different od row widths.
printf 'pieces/core.2.1\n' > batch.list
export ANTT=true
bash -euo pipefail -c 'step() { cat; }; parse batch' > parsed
grep -Fx 'parse_pieces [ ([], joined [ [ 99, 97, 102, 195, 169, 10 ], ]), ]' parsed
if bash -euo pipefail -c 'step() { cat; }; od() { return 1; }; parse batch'; then exit 1; fi
echo 'stage0 input tests passed'
