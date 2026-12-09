#!/usr/bin/env bash
# Re-fetch every repo's Dependabot counts, rebuild the dashboard, and replace the
# frame's content in place. Reload the frame in the browser to see the new numbers.
#
# Needs FRAME_PAT in the environment (see README.md) and an authenticated `gh`.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

"$DIR/fetch-vulns.sh"
python3 "$DIR/build-frame.py"

if [ -z "${FRAME_PAT:-}" ]; then
  echo "FRAME_PAT is not set — rebuilt $DIR/index.html locally but did not upload." >&2
  echo "See README.md for how to set it, then re-run." >&2
  exit 1
fi

SLUG=$(cat "$DIR/.slug" 2>/dev/null || true)

if [ -z "$SLUG" ]; then
  resp=$(curl -fsSL -X POST https://frame.clearme.com/api/v1/frames \
    -H "Authorization: Bearer $FRAME_PAT" \
    -F "file=@$DIR/index.html" \
    -F "title=SP-4068 vulnerability counts and remediation SLA by repo" \
    -F "visibility=public")
  printf '%s' "$resp" | jq -r '.slug' > "$DIR/.slug"
  printf '%s' "$resp" | jq -r '"new frame: " + .url'
else
  curl -fsSL -X PUT "https://frame.clearme.com/api/v1/frames/$SLUG/content" \
    -H "Authorization: Bearer $FRAME_PAT" \
    -F "file=@$DIR/index.html" > /dev/null
  echo "frame updated: https://frame.clearme.com/$SLUG"
fi
