#!/usr/bin/env bash
# From your laptop: show what the server scraper has been doing, then pull its results.
#   git config vps.host <ssh-alias>   # once, stays in this clone's .git/config
#   ./vps/status.sh                   # add --no-pull to skip `git pull`
host=${VPS_HOST:-$(git -C "$(dirname "$0")" config --get vps.host)}
[ -n "$host" ] || { echo "Set the server: git config vps.host <ssh-alias>"; exit 1; }
ssh "$host" '
  echo "── last hourly runs"; grep -E "=== start|pushed|no changes|failed|skipped|merging" ~/job-scraper-hourly.log 2>/dev/null | tail -12
  if tmux has-session -t li-backfill 2>/dev/null; then
    echo "── LinkedIn backfill: running"; grep -E "^===" ~/li-backfill.log | tail -2
    echo "   finished terms: $(ls ~/li-backfill-done 2>/dev/null | wc -l) of 6"
  fi
  echo "── next run: minute 17 of every hour (server time $(date -u +%H:%MZ))"'
[ "${1:-}" = "--no-pull" ] || { echo "── git pull"; git -C "$(dirname "$0")/.." pull --rebase --autostash -q origin main && git -C "$(dirname "$0")/.." log --oneline -3; }
