#!/usr/bin/env bash
# Pass only if Argus reported a problem in the planted file.
# Usage: found.sh <planted file> <argus-results.json>...
set -euo pipefail
file=$1
shift

if jq --exit-status --slurp --arg file "$file" \
  'any(.[].results[].findings[]; .location // "" | contains($file))' "$@" > /dev/null; then
  echo "Argus reported the planted problem in $file."
else
  echo "::error::Argus did not report the planted problem in $file."
  exit 1
fi
