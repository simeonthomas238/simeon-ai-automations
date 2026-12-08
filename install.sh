#!/usr/bin/env bash
# Install the fix-vuln, test-coverage and team-vuln-cleanup skills into ~/.claude/skills.
#
#   curl -fsSL https://raw.githubusercontent.com/simeonthomas238/simeon-ai-automations/main/install.sh | bash
#
# Env overrides: REPO, REF, CLAUDE_SKILLS_DIR
set -euo pipefail

REPO="${REPO:-simeonthomas238/simeon-ai-automations}"
REF="${REF:-main}"
SKILLS_DIR="${CLAUDE_SKILLS_DIR:-$HOME/.claude/skills}"
CONFIG="$HOME/.claude/org-config.md"
SKILLS=(fix-vuln test-coverage team-vuln-cleanup)

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

echo "→ downloading ${REPO}@${REF}"
curl -fsSL "https://github.com/${REPO}/archive/refs/heads/${REF}.tar.gz" | tar -xzf - -C "$tmp"

manifest="$(find "$tmp" -maxdepth 3 -type f -path '*/.claude-plugin/marketplace.json' | head -1)"
if [ -z "$manifest" ]; then
  echo "✗ unexpected archive layout — could not find marketplace.json" >&2
  exit 1
fi
root="$(cd "$(dirname "$manifest")/.." && pwd)"
src="$root/plugins/vuln-remediation/skills"

mkdir -p "$SKILLS_DIR" "$(dirname "$CONFIG")"
for s in "${SKILLS[@]}"; do
  dst="$SKILLS_DIR/$s"
  if [ -e "$dst" ] || [ -L "$dst" ]; then
    backup="${dst}.backup.$(date +%s)"
    mv "$dst" "$backup"
    echo "  ! existing ${s} moved aside → ${backup}"
  fi
  cp -R "$src/$s" "$dst"
  echo "  ✓ ${s} → ${dst}"
done

if [ -f "$CONFIG" ]; then
  echo "  ✓ org config already present → ${CONFIG} (left untouched)"
else
  cp "$root/org-config.example.md" "$CONFIG"
  echo "  ✓ org config template → ${CONFIG}"
  NEEDS_CONFIG=1
fi

cat <<EOF

Installed. Restart Claude Code (or run /doctor) so it picks up the new skills, then:

  /fix-vuln <dependabot-alert-url>     # or a CVE, or "fix the highs" in a Java repo
  /test-coverage                       # verify a PR, branch, or latest main
  /team-vuln-cleanup                   # sweep every repo that reports to your vuln channel

EOF

if [ "${NEEDS_CONFIG:-0}" = "1" ]; then
  cat <<EOF
One-time setup: fill in ${CONFIG} with your org's artifact proxy, GitHub orgs,
platform-BOM repo path, and (optionally) vuln epic. Anything you leave blank, the skills
will ask you for on first use rather than guess.
EOF
fi
