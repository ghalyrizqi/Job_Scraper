#!/usr/bin/env bash
# Hourly scrape on a server, pushing results to GitHub.
#
# Replaces the GitHub Actions schedules for LinkedIn, Indeed and Glassdoor: on this fork
# GitHub fires them unreliably, and LinkedIn throttles GitHub's runners so much
# that one LinkedIn run blocks the shared commit queue for hours.
#
# Sync model: GitHub is the hub. The Mac pushes code/config; this script pulls
# them every run, scrapes, and pushes output/. On the Mac, `git pull` gets the
# jobs, and GitHub Pages serves the dashboard.
#
# Setup (once, on the server):
#   python3 -m venv ~/.venvs/job-scraper
#   ~/.venvs/job-scraper/bin/pip install -r requirements.txt requests beautifulsoup4
#   crontab:  17 * * * *  $HOME/job-scraper/vps/hourly.sh >> $HOME/job-scraper-hourly.log 2>&1
#
# Optional ~/.job-scraper.env (KEY=value lines) for PUSHOVER_TOKEN, PUSHOVER_USER,
# NOTIFY_MIN_FIT, JOBSPY_PROXIES. SOURCES picks the scrapers (default below).

set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

exec 9>/tmp/job-scraper-hourly.lock
flock -n 9 || { echo "$(date -u +%FT%TZ) previous run still going, skipping"; exit 0; }

[ -f "$HOME/.job-scraper.env" ] && { set -a; . "$HOME/.job-scraper.env"; set +a; }
PY=${PY:-$HOME/.venvs/job-scraper/bin/python}
SOURCES=${SOURCES:-"linkedin indeed glassdoor"}  # google_jobs needs SERPAPI_API_KEY; glassdoor works here but 403s on GitHub
export PYTHONWARNINGS=${PYTHONWARNINGS:-ignore}  # pandas fillna warnings flood the log
export PYTHONUNBUFFERED=1  # so a run killed by timeout still leaves its progress in the log
BACKFILL_SESSION=${BACKFILL_SESSION:-li-backfill}          # tmux session of a running LinkedIn backfill
BACKFILL_DONE_DIR=${BACKFILL_DONE_DIR:-$HOME/li-backfill-done}  # finished per-term backfill files

log() { echo "$(date -u +%FT%TZ) $*"; }

record_run() {  # $1 = workflow name, $2 = output json
  "$PY" - "$1" "$2" <<'EOF'
import json, sys
from datetime import datetime, timezone
name, path = sys.argv[1], sys.argv[2]
try:
    total = int(json.load(open(path, encoding="utf-8")).get("total", 0))
except (OSError, ValueError):
    total = 0
entry = {"workflow": name, "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "job_count": total, "run_id": "vps", "run_attempt": ""}
with open("output/workflow_runs.jsonl", "a", encoding="utf-8") as f:
    f.write(json.dumps(entry, sort_keys=True) + "\n")
EOF
}

commit_push() {  # $1 = label, rest = output files of that source
  local label=$1; shift
  git add -f "$@" output/workflow_runs.jsonl output/all_jobs.json output/notified.json 2>/dev/null
  [ -d output/deltas ] && git add -f output/deltas/
  if git diff --cached --quiet; then log "$label: no changes"; return 0; fi
  git commit -qm "chore: update $label listings [$(date -u '+%Y-%m-%d %H:%MZ')] (vps)"
  for i in 1 2 3; do
    git pull -q --rebase -X ours origin main && git push -q origin main && { log "$label: pushed"; return 0; }
    sleep $((i * 20))
  done
  log "$label: push failed"; return 1
}

log "=== start (sources: $SOURCES)"
if ! git pull -q --rebase --autostash origin main; then
  git rebase --abort 2>/dev/null; log "pull failed, skipping this run"; exit 1
fi
# Reinstall deps only when requirements.txt changed.
req_hash=$(sha256sum requirements.txt | cut -c1-16)
if [ "$(cat "$HOME/.venvs/job-scraper/.req" 2>/dev/null)" != "$req_hash" ]; then
  "$PY" -m pip install -q -r requirements.txt requests beautifulsoup4 && echo "$req_hash" > "$HOME/.venvs/job-scraper/.req"
fi

backfill_running=false
tmux has-session -t "$BACKFILL_SESSION" 2>/dev/null && backfill_running=true

# Finished backfill terms (even while later terms still run): merge them into
# all_jobs.json, which accumulates, so each term reaches the dashboard within the hour.
if compgen -G "$BACKFILL_DONE_DIR/linkedin_backfill_*.json" >/dev/null; then
  log "merging LinkedIn backfill from $BACKFILL_DONE_DIR"
  mv "$BACKFILL_DONE_DIR"/linkedin_backfill_*.json output/
  if "$PY" scrape_jobs.py --linkedin-merge-backfill; then
    record_run linkedin output/linkedin_jobs.json
    commit_push "linkedin backfill" output/linkedin_jobs.json output/linkedin_jobs.md output/linkedin_jobs.html
  else
    log "backfill merge failed; term files left in output/"
  fi
fi

for src in $SOURCES; do
  case $src in
    linkedin)
      # Same IP as the backfill: let the backfill have LinkedIn to itself.
      if $backfill_running; then log "linkedin: skipped while backfill runs"; continue; fi
      flag=--linkedin-only; base=linkedin ;;
    indeed)      flag=--indeed-only;      base=indeed ;;
    glassdoor)   flag=--glassdoor-only;   base=glassdoor ;;
    google_jobs) flag=--google-jobs-only; base=google_jobs ;;
    *) log "unknown source $src"; continue ;;
  esac
  log "$src: scraping"
  if timeout 50m "$PY" scrape_jobs.py "$flag"; then
    record_run "$src" "output/${base}_jobs.json"
    commit_push "${src//_/ }" "output/${base}_jobs.json" "output/${base}_jobs.md" "output/${base}_jobs.html"
  else
    log "$src: scrape failed (exit $?)"
    git checkout -q -- output/ 2>/dev/null   # drop partial output so the next pull is clean
  fi
done
log "=== done"
