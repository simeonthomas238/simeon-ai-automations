#!/usr/bin/env bash
# Fetch open alert counts per repo tracked under SP-4068, across all three GitHub
# alert sources: Dependabot, code scanning (CodeQL) and secret scanning.
# repos.txt lines: owner/repo|SP-1234,SP-5678
set -uo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="${1:-$DIR/data.json}"
JOBS="${JOBS:-6}"

# Remediation SLA in days, per severity. Source of truth is the Vulnerability and
# Patch Management Guide V3.1 (2026-08-27); its Record of Changes dates the SLA
# revision to V3.0 on 2026-07-10. Critical/High were cut there (30->7, 60->14);
# Moderate/Low were left unchanged. Several Confluence pages still publish the
# superseded 30/60 — do not read limits off them.
# CLEAR1 Gov in-boundary components use a different table (Critical or High 30,
# Moderate 90, Low 180) and CISA KEV due dates override when stricter; neither is
# modelled here, since every repo in repos.txt is commercial.
SLA_CRITICAL="${SLA_CRITICAL:-7}"
SLA_HIGH="${SLA_HIGH:-14}"
SLA_MEDIUM="${SLA_MEDIUM:-90}"
SLA_LOW="${SLA_LOW:-120}"
SLA_JSON=$(jq -nc \
  --argjson c "$SLA_CRITICAL" --argjson h "$SLA_HIGH" \
  --argjson m "$SLA_MEDIUM" --argjson l "$SLA_LOW" \
  '{critical:$c, high:$h, medium:$m, low:$l,
    confirmed:{critical:true, high:true, medium:true, low:true}}')

# Per-severity SLA rollup shared by the Dependabot and code-scanning fetchers.
# Input: an array of {sev, days}. Ages are whole days floored from created_at, so
# an alert exactly at the limit counts as within SLA; only days > limit breaches.
SLA_ROLLUP='
  def slaRollup($aged; $sla):
    ["critical","high","medium","low"]
    | map(. as $k
          | ($aged | map(select(.sev == $k))) as $g
          | $sla[$k] as $lim
          | { key: $k, limit: $lim,
              total: ($g | length),
              within: ($g | map(select(.days <= $lim)) | length),
              breached: ($g | map(select(.days > $lim)) | length),
              worstDays: ($g | map(.days) | max) })
    | map(select(.total > 0));
'

# GitHub distinguishes "scanned, nothing open" (empty array) from "never scanned" /
# "feature off" (404 + message). That difference is what the coverage columns report,
# so it must not collapse into a plain 0.
classify() {
  local msg="$1" kind="$2" lower
  lower=$(printf '%s' "$msg" | tr '[:upper:]' '[:lower:]')
  case "$lower" in
    *"no analysis"*) echo "never-run" ;;
    *"disabled"*|*"not enabled"*|*"advanced security"*) echo "disabled" ;;
    *"must have admin"*|*"resource not accessible"*|*"forbidden"*) echo "no-access" ;;
    *"not found"*) if [ "$kind" = code ]; then echo "never-run"; else echo "no-access"; fi ;;
    *) echo "unavailable" ;;
  esac
}

fetch_dependabot() {
  local full="$1" json err
  json=$(gh api --paginate "repos/$full/dependabot/alerts?state=open&per_page=100" 2>/dev/null)
  if [ -z "$json" ] || [ "${json:0:1}" != "[" ]; then
    err=$(printf '%s' "$json" | jq -r '.message? // empty' 2>/dev/null)
    jq -n --arg e "${err:-no access or Dependabot disabled}" \
      '{error:$e, critical:0, high:0, medium:0, low:0, total:0, sla:[], breaches:[]}'
    return
  fi
  printf '%s' "$json" | jq -s --argjson sla "$SLA_JSON" "$SLA_ROLLUP"'
    (add // []) as $a
    | ($a | map(.security_advisory.severity)) as $s
    | ($a | map({ sev:  .security_advisory.severity,
                  days: (((now - (.created_at | fromdateiso8601)) / 86400) | floor),
                  pkg:  .dependency.package.name,
                  ghsa: .security_advisory.ghsa_id,
                  url:  .html_url })) as $aged
    | { critical: ($s | map(select(. == "critical")) | length),
        high:     ($s | map(select(. == "high"))     | length),
        medium:   ($s | map(select(. == "medium"))   | length),
        low:      ($s | map(select(. == "low"))      | length),
        total:    ($a | length),
        ecosystems: ($a | map(.dependency.package.ecosystem) | unique),
        oldest:    ($a | map(.created_at) | sort | first),
        topPackages: ($a | map(select(.security_advisory.severity == "critical" or .security_advisory.severity == "high"))
                         | group_by(.dependency.package.name)
                         | map({name: .[0].dependency.package.name, count: length})
                         | sort_by(-.count) | .[0:3]),
        sla: slaRollup($aged; $sla),
        breaches: ($aged
                   | map(select(.days > ($sla[.sev] // 100000)))
                   | sort_by(-.days) | .[0:5]),
        # Scored-severity breaches kept as their own list. Filtering the truncated
        # `breaches` top-5 instead would hide a crit/high breach behind five older
        # medium ones and report worstDays from a severity that is not scored.
        breachesScored: ($aged
                   | map(select((.sev == "critical" or .sev == "high")
                                and .days > ($sla[.sev] // 100000)))
                   | sort_by(-.days) | .[0:5]) }'
}

fetch_code() {
  local full="$1" json err state
  json=$(gh api --paginate "repos/$full/code-scanning/alerts?state=open&per_page=100" 2>/dev/null)
  if [ -z "$json" ] || [ "${json:0:1}" != "[" ]; then
    err=$(printf '%s' "$json" | jq -r '.message? // empty' 2>/dev/null)
    state=$(classify "$err" code)
    jq -n --arg s "$state" --arg e "$err" \
      '{state:$s, note:$e, critical:0, high:0, medium:0, low:0, quality:0, total:0,
        tools:[], oldest:null, topRules:[], sla:[], breaches:[]}'
    return
  fi
  printf '%s' "$json" | jq -s --argjson sla "$SLA_JSON" "$SLA_ROLLUP"'
    (add // []) as $a
    | ($a | map(.rule.security_severity_level // "none")) as $s
    | ($a | map(select(.rule.security_severity_level != null)
              | { sev:  .rule.security_severity_level,
                  days: (((now - (.created_at | fromdateiso8601)) / 86400) | floor),
                  pkg:  .rule.id,
                  ghsa: null,
                  url:  .html_url })) as $aged
    | { state: "ok",
        note: "",
        critical: ($s | map(select(. == "critical")) | length),
        high:     ($s | map(select(. == "high"))     | length),
        medium:   ($s | map(select(. == "medium"))   | length),
        low:      ($s | map(select(. == "low"))      | length),
        quality:  ($s | map(select(. == "none"))     | length),
        total:    ($a | length),
        tools:    ($a | map(.tool.name) | unique),
        oldest:   ($a | map(.created_at) | sort | first),
        topRules: ($a | group_by(.rule.id)
                      | map({id: .[0].rule.id,
                             sev: (.[0].rule.security_severity_level // "none"),
                             count: length})
                      | sort_by(-.count) | .[0:3]),
        sla: slaRollup($aged; $sla),
        breaches: ($aged
                   | map(select(.days > ($sla[.sev] // 100000)))
                   | sort_by(-.days) | .[0:5]) }'
}

fetch_secrets() {
  local full="$1" json err state
  json=$(gh api --paginate "repos/$full/secret-scanning/alerts?state=open&per_page=100" 2>/dev/null)
  if [ -z "$json" ] || [ "${json:0:1}" != "[" ]; then
    err=$(printf '%s' "$json" | jq -r '.message? // empty' 2>/dev/null)
    state=$(classify "$err" secret)
    jq -n --arg s "$state" --arg e "$err" \
      '{state:$s, note:$e, total:0, active:0, inactive:0, unknown:0, bypassed:0,
        oldest:null, types:[], overSla:0, worstDays:null}'
    return
  fi
  # .secret holds the leaked credential itself; this dashboard is published as a
  # public frame, so only counts, type names and validity may leave here.
  printf '%s' "$json" | jq -s --argjson sla "$SLA_JSON" '
    (add // []) as $a
    | ($a | map(.validity // "unknown")) as $v
    | ($a | map(((now - (.created_at | fromdateiso8601)) / 86400) | floor)) as $ages
    | { state: "ok",
        note: "",
        total:    ($a | length),
        # Secret scanning carries no severity, so the Security First goal does not
        # name an SLA for it. A committed live credential is at least Critical, so
        # these are measured against the Critical clock and reported separately
        # rather than folded into the headline crit/high figure.
        overSla:   ($ages | map(select(. > $sla.critical)) | length),
        worstDays: ($ages | max),
        active:   ($v | map(select(. == "active"))   | length),
        inactive: ($v | map(select(. == "inactive")) | length),
        unknown:  ($v | map(select(. != "active" and . != "inactive")) | length),
        bypassed: ($a | map(select(.push_protection_bypassed == true)) | length),
        oldest:   ($a | map(.created_at) | sort | first),
        types:    ($a | group_by(.secret_type_display_name)
                      | map({name: (.[0].secret_type_display_name // .[0].secret_type),
                             count: length,
                             active:   (map(select(.validity == "active"))   | length),
                             inactive: (map(select(.validity == "inactive")) | length),
                             unknown:  (map(select(.validity != "active" and .validity != "inactive")) | length)})
                      | sort_by(-.count)) }'
}

fetch_one() {
  local full="$1" jira="$2"
  jq -n --arg r "$full" --arg j "$jira" \
    --argjson dep "$(fetch_dependabot "$full")" \
    --argjson code "$(fetch_code "$full")" \
    --argjson sec "$(fetch_secrets "$full")" \
    '{repo:$r, jira:$j} + $dep + {code:$code, secrets:$sec}'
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

jq -s --arg ts "$(date -u +%Y-%m-%dT%H:%M:%SZ)" --argjson sla "$SLA_JSON" '
  sort_by(-(.critical*1000 + .high*100 + .medium*10 + .low)) as $repos
  # Org-wide rollup. "within SLA" is measured over Critical + High only, because
  # that is what the Security First goal scores; Medium/Low limits are unconfirmed
  # and are reported separately so they cannot flatter or distort the headline.
  | ( ["critical","high","medium","low"]
      | map(. as $k
            | ($repos | map(.sla // []) | flatten | map(select(.key == $k))) as $g
            | { key: $k, limit: $sla[$k], confirmed: $sla.confirmed[$k],
                total:    ($g | map(.total)    | add // 0),
                within:   ($g | map(.within)   | add // 0),
                breached: ($g | map(.breached) | add // 0),
                worstDays: ($g | map(.worstDays) | map(select(. != null)) | max),
                repos:    ($g | map(select(.breached > 0)) | length) }) ) as $bysev
  | ($bysev | map(select(.key == "critical" or .key == "high"))) as $scored
  | { fetchedAt: $ts,
      sla: $sla,
      slaSummary: {
        bySeverity: $bysev,
        scored: { total:    ($scored | map(.total)    | add // 0),
                  within:   ($scored | map(.within)   | add // 0),
                  breached: ($scored | map(.breached) | add // 0) },
        breachedRepos: ( $repos
                         | map( ((.breachesScored // []) ) as $chb
                                | { repo: .repo, jira: .jira,
                                    breached: ((.sla // []) | map(select(.key == "critical" or .key == "high"))
                                                           | map(.breached) | add // 0),
                                    worstDays: ($chb | map(.days) | max),
                                    worst: ($chb | first) })
                         | map(select(.breached > 0))
                         | sort_by(-(.worstDays // 0)) ),
        secrets: { overSla:   ($repos | map(.secrets.overSla // 0) | add // 0),
                   worstDays: ($repos | map(.secrets.worstDays) | map(select(. != null)) | max),
                   repos:     ($repos | map(select((.secrets.overSla // 0) > 0)) | length) },
        code: { breached: ($repos | map((.code.sla // []) | map(select(.key == "critical" or .key == "high"))
                                                         | map(.breached) | add // 0) | add // 0) }
      },
      repos: $repos }' \
  "$TMP"/*.json > "$OUT"

jq -r '
  .repos as $r
  | "\($r|length) repos @ \(.fetchedAt)",
    "  dependabot — crit \($r|map(.critical)|add) / high \($r|map(.high)|add) / med \($r|map(.medium)|add) / low \($r|map(.low)|add); errors: \($r|map(select(.error))|length)",
    "  code scan  — \($r|map(.code.total)|add) open across \($r|map(select(.code.total>0))|length) repos; scanned: \($r|map(select(.code.state=="ok"))|length), never run: \($r|map(select(.code.state=="never-run"))|length)",
    "  secrets    — \($r|map(.secrets.total)|add) open across \($r|map(select(.secrets.total>0))|length) repos; active: \($r|map(.secrets.active)|add), enabled: \($r|map(select(.secrets.state=="ok"))|length)"
' "$OUT"

jq -r '
  .slaSummary as $s
  | .sla as $sla
  | "  SLA        — crit <= \($sla.critical)d, high <= \($sla.high)d, mod <= \($sla.medium)d, low <= \($sla.low)d",
    "    scored (crit+high): \($s.scored.within)/\($s.scored.total) within SLA"
      + (if $s.scored.total > 0
         then " = \((100 * $s.scored.within / $s.scored.total) | floor)%, \($s.scored.breached) breached"
         else "" end),
    ( $s.bySeverity[]
      | "    \(.key): \(.breached)/\(.total) breached, worst \(.worstDays // 0)d"
        + (if .confirmed then "" else " (limit \(.limit)d UNCONFIRMED)" end) ),
    "    repos with a crit/high breach: \($s.breachedRepos|length)",
    "    secrets over critical clock: \($s.secrets.overSla) in \($s.secrets.repos) repos"
' "$OUT"
