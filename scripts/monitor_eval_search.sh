#!/usr/bin/env bash
# Append eval search status every INTERVAL_SEC (default 300 = 5 min).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
EVAL_DIR="${ROOT}/data/eval"
INTERVAL_SEC="${1:-300}"
MONITOR_LOG="${EVAL_DIR}/monitor.log"

mkdir -p "$EVAL_DIR"

echo "[monitor] logging to ${MONITOR_LOG} every ${INTERVAL_SEC}s (Ctrl+C to stop)" | tee -a "$MONITOR_LOG"

snapshot() {
  echo ""
  echo "========== $(date -u '+%Y-%m-%d %H:%M:%S UTC') =========="
  if [[ -f "${EVAL_DIR}/run_progress.json" ]]; then
    echo "--- run_progress.json ---"
    cat "${EVAL_DIR}/run_progress.json"
  else
    echo "(no run_progress.json yet)"
  fi
  echo "--- search_run.log (last 25 lines) ---"
  if [[ -s "${EVAL_DIR}/search_run.log" ]]; then
    tail -n 25 "${EVAL_DIR}/search_run.log"
  else
    echo "(search_run.log empty — Python stdout redirect often fails to flush on OneDrive; use run_progress.json)"
  fi
  if [[ -f "${EVAL_DIR}/search_summary.csv" ]]; then
    echo "(search_summary.csv exists — run finished)"
  fi
}

# First snapshot immediately so the terminal shows activity
snapshot | tee -a "$MONITOR_LOG"

while true; do
  sleep "$INTERVAL_SEC"
  snapshot | tee -a "$MONITOR_LOG"
done