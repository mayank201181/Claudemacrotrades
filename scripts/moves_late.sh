#!/usr/bin/env bash
# The waiting part of moves_late.yml: every ten minutes for five hours.
set -euo pipefail
site=github.com/${GITHUB_REPOSITORY}.git
data=$(mktemp -d)
for try in $(seq 31); do
  [ "$try" = 1 ] || sleep "${EVERY:-600}"
  # Eurex asks for 30 seconds between calls and a History run reads it too. That run's own edition starts this again.
  busy=$(gh api "repos/${GITHUB_REPOSITORY}/actions/workflows/history.yml/runs?status=in_progress&per_page=1" \
    --jq .total_count) || continue
  if [ "$busy" != 0 ]; then echo "A History run is on: its edition will follow."; exit 0; fi
  rm -rf "$data"
  git clone -q --depth 1 -b seasonality-data "${REMOTE:-https://$site}" "$data" || continue
  left=0
  python -m seasonality.moves_late "$data" || left=$?
  if [ "$left" != 0 ] && [ "$left" != 75 ]; then exit "$left"; fi
  if [ -n "$(git -C "$data" status --porcelain)" ]; then
    # A late settlement can be the first close for a newly listed date.
    if [ -f "$data/moves_dates.json" ]; then
      git -C "$data" add -- 'moves_dates/????-??-??.json'
    fi
    git -C "$data" -c user.name='seasonality bot' -c user.email='actions@users.noreply.github.com' \
      commit -q -a -m "Moves settlements $(date -u +%FT%TZ)"
    # Never forced: when a newer edition is out this fails, and that edition has its own wait.
    git -C "$data" push -q "${REMOTE:-https://x-access-token:${GH_TOKEN}@$site}" HEAD:seasonality-data
  fi
  if [ "$left" = 0 ]; then exit 0; fi
done
echo "Not out after five hours. The next edition fills the day in."
