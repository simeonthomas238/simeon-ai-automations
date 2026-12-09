#!/bin/sh
set -e
cd "$(dirname "$0")"
T=$(cat ~/.frame-token)
SLUG=$(cat .slug 2>/dev/null || true)
code=$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $T" "https://frame.clearme.com/api/v1/frames/$SLUG")
echo "GET $SLUG -> $code"
case "$code" in
  200) echo "frame exists; PUT 404 is server-side, ask in #frame"; exit 1 ;;
  302) echo "not on WARP; connect and re-run"; exit 1 ;;
  404)
    existing=$(curl -fsS -H "Authorization: Bearer $T" https://frame.clearme.com/api/v1/frames \
      | jq -r '.. | objects | select(has("slug")) | select((.title // "") | startswith("SP-4068")) | .slug' | head -1)
    if [ -n "$existing" ]; then
      echo "found existing SP-4068 frame: $existing"
      echo "$existing" > .slug
    else
      echo "no existing frame; will create new"
      mv .slug .slug.old
    fi
    FRAME_PAT="$T" ./refresh.sh
    ;;
  *) echo "unexpected status"; exit 1 ;;
esac
