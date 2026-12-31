#!/usr/bin/env bash
# Works from an extracted ZIP in Windows Git Bash or from Bash on Linux.
set -euo pipefail
cd -- "$(dirname -- "$0")"
umask 077
export PYTHONDONTWRITEBYTECODE=1
export PYTHONUTF8=1
if command -v python >/dev/null 2>&1 && python -c 'import sys; sys.exit(sys.version_info < (3,11))' >/dev/null 2>&1; then
    launcher=(python)
elif command -v py >/dev/null 2>&1 && py -3 -c 'import sys; sys.exit(sys.version_info < (3,11))' >/dev/null 2>&1; then
    launcher=(py -3)
elif command -v python3 >/dev/null 2>&1 && python3 -c 'import sys; sys.exit(sys.version_info < (3,11))' >/dev/null 2>&1; then
    launcher=(python3)
else
    echo "Python 3.11 or later is required. Python 3.12 is recommended." >&2
    exit 2
fi
run_lens() { "${launcher[@]}" -m forensic_lens "$@"; }
echo "1/3   Running the offline test suite"
"${launcher[@]}" -m unittest discover -s tests
mkdir -p runs
session="$(mktemp -d runs/session.XXXXXXXX)"
echo "2/3   Replaying the synthetic case"
run_lens demo --out "$session/exercise"
echo "3/3   Sealing, transferring and verifying the two example files"
first="$(run_lens seal example --case FL-002 --actor Lab-A --parents example-parents.json --out "$session/first.json")"
second="$(run_lens transfer example --receipt "$session/first.json" --pin "${first%$'\r'}" --actor Lab-A --to Lab-B --out "$session/second.json")"
run_lens audit example --receipt "$session/second.json" --pin "${second%$'\r'}" --out "$session/clean"
if command -v sha256sum >/dev/null 2>&1; then
    for bundle in "$session/exercise" "$session/clean"; do
        ( cd "$bundle" && sha256sum -c SHA256SUMS.txt )
    done
fi
printf '\nPASS   Open %s/exercise/index.html for the flagged case.\n' "$session"
printf '       Open %s/clean/index.html for the intact folder.\n' "$session"
