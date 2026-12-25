#!/usr/bin/env bash
# Pass only if Argus reported the planted problem, by its rule, in the planted file.
# Usage: found.sh <part of the rule's id> <planted file> <argus-results.json>...
set -euo pipefail
rule=$1
file=$2
shift 2

if jq --exit-status --slurp --arg rule "$rule" --arg file "$file" \
  'any(.[].results[].findings[]; (.id | contains($rule)) and (.location // "" | contains($file)))' "$@" > /dev/null; then
  echo "Argus reported $rule in $file."
else
  echo "::error::Argus did not report $rule in $file."
  exit 1
fi
