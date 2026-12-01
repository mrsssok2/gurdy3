#!/usr/bin/env bash
# Continuation of scripts/queue_needed_scans.sh (2026-12-01, INC-20261201-13): the remaining rounds only, and before EVERY round it
# first yields to another project's waiting job (scripts/lib_yield.sh: Gurdy 4.0's red-team v2 needs a 600 s quiet window and lost the
# lock to our 300 s gate every time), THEN waits for lock free + load1 < 8 for 5 min (lib_wait_quiet.sh). Same commands and outputs as
# queue_needed_scans.sh. Results NOT committed (reviewed first).
#   AFTER_PID=<running try> YIELD_PID=<pid> YIELD_LOG=/tmp/redteam_v2.out YIELD_LINE='heldout_v2: done' \
#     nohup scripts/queue_needed_scans_b.sh > /tmp/queue_needed_scans_b.out 2>&1 &
#   RUNS (default "full_r2 needed_r2"); DRY_RUN=1 = print only. Body in main() (INC-20261129-12). Do not edit while it runs.
main() {
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=${OUT:-docs/results/data/needed_scans_queue}; mkdir -p "$OUT"; LOG=$OUT/queue.log
log() { echo "$(date -u +%T) $*" | tee -a "$LOG"; }
source scripts/lib_wait_quiet.sh
source scripts/lib_yield.sh
IDS=${IDS:-"mini_cone_3 mini_toolbox_3"}
log "queue_needed_scans_b: runs ${RUNS:-full_r2 needed_r2}; yield to pid ${YIELD_PID:-none}"
if [ "${DRY_RUN:-0}" != 1 ] && [ -n "${AFTER_PID:-}" ]; then
  log "waiting for pid $AFTER_PID to exit ($(ps -o args= -p "$AFTER_PID" 2>/dev/null || echo gone))"
  tail --pid="$AFTER_PID" -f /dev/null; log "pid $AFTER_PID exited"
fi
local run mode k extra name t0 rc
for run in ${RUNS:-full_r2 needed_r2}; do
  mode=${run%_r*}; k=${run##*_r}
  case "$mode" in full|needed) ;; *) log "bad run $run"; return 2 ;; esac
  extra=""; [ "$mode" = needed ] && extra="--search-scan needed"
  name=needed_scans_${mode}_r$k
  if [ "${DRY_RUN:-0}" = 1 ]; then
    log "would: yield_wait; wait_quiet; FETCH_EXTRA_ADD=\"$extra\" IDS=\"$IDS\" ROUNDS=1 RETEST_NAME=$name scripts/queue_1129_retest.sh"; continue
  fi
  yield_wait log
  wait_quiet log
  log "$name: start"; t0=$(date +%s)
  FETCH_EXTRA_ADD="$extra" IDS="$IDS" ROUNDS=1 RETEST_NAME=$name scripts/queue_1129_retest.sh >> "$OUT/$name.out" 2>&1; rc=$?
  log "$name: rc=$rc after $(( ($(date +%s) - t0) / 60 )) min"
done
log "done; docker ps: $(docker ps -q 2>/dev/null | wc -l) containers"
}
main "$@"; exit $?
