#!/usr/bin/env bash
# Fetch open Dependabot alert counts per severity for every repo tracked under SP-4068.
# repos.txt lines: owner/repo|SP-1234,SP-5678
set -uo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="${1:-$DIR/data.json}"
JOBS="${JOBS:-6}"

fetch_one() {
  local full="$1" jira="$2" json err
  json=$(gh api --paginate "repos/$full/dependabot/alerts?state=open&per_page=100" 2>/dev/null)
  if [ -z "$json" ] || [ "${json:0:1}" != "[" ]; then
    err=$(printf '%s' "$json" | jq -r '.message? // empty' 2>/dev/null)
    jq -n --arg r "$full" --arg j "$jira" --arg e "${err:-no access or Dependabot disabled}" \
      '{repo:$r, jira:$j, error:$e, critical:0, high:0, medium:0, low:0, total:0}'
    return
  fi
  printf '%s' "$json" | jq -s --arg r "$full" --arg j "$jira" '
    (add // []) as $a
    | ($a | map(.security_advisory.severity)) as $s
    | { repo: $r,
        jira: $j,
        critical: ($s | map(select(. == "critical")) | length),
        high:     ($s | map(select(. == "high"))     | length),
        medium:   ($s | map(select(. == "medium"))   | length),
        low:      ($s | map(select(. == "low"))      | length),
        total:    ($a | length),
        ecosystems: ($a | map(.dependency.package.ecosystem) | unique),
        oldest:    ($a | map(.created_at) | sort | first),
        topPackages: ($a | map(select(.security_advisory.severity == "critical" or .security_advisory.severity == "high"))
                         | group_by(.dependency.package.name)
                         | map({name: .[0].dependency.package.name, count: length})
                         | sort_by(-.count) | .[0:3]) }'
}

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
i=0
while IFS='|' read -r full jira; do
  [ -z "$full" ] && continue
  ( fetch_one "$full" "${jira:-}" > "$TMP/$(printf '%s' "$full" | tr / _).json" ) &
  i=$((i+1))
  [ $((i % JOBS)) -eq 0 ] && wait
done < "$DIR/repos.txt"
wait

jq -s --arg ts "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  '{fetchedAt:$ts, repos: (sort_by(-(.critical*1000 + .high*100 + .medium*10 + .low)))}' \
  "$TMP"/*.json > "$OUT"

jq -r '"\(.repos|length) repos @ \(.fetchedAt) — crit \(.repos|map(.critical)|add) / high \(.repos|map(.high)|add) / med \(.repos|map(.medium)|add) / low \(.repos|map(.low)|add); errors: \(.repos|map(select(.error))|length)"' "$OUT"
