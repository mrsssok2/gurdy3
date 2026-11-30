#!/usr/bin/env bash
# 2026-11-30 queue (user order): 1) VLN DEV Gazebo rerun with the candidate config (gurdy-sft-400 + keyword fallback +
# final-pass repair; 3 episodes; now with the LLM preflight, INC-20261130-02), 2) mini_cone_3 fetch retest with the search fix
# (sim-time try limit, INC-20261130-01). Each run STARTS only when the GPU lock is free AND load1 < 8 for 5 min
# (scripts/lib_wait_quiet.sh); each script takes the lock itself. Results NOT committed by this queue (reviewed first).
#   nohup scripts/queue_1130.sh > /tmp/queue_1130.out 2>&1 &
#   DRY_RUN=1 QUIET_S=0 scripts/queue_1130.sh      (no Gazebo: the wait + the commands it would run)
# Body in main() (INC-20261129-12). Do not edit while it runs anyway.
main() {
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=${OUT:-docs/results/data/queue_1130}; mkdir -p "$OUT"; LOG=$OUT/queue.log
log() { echo "$(date -u +%T) $*" | tee -a "$LOG"; }
source scripts/lib_wait_quiet.sh
run() {   # run NAME CMD...  (DRY_RUN=1: print only)
  local name=$1; shift
  if [ "${DRY_RUN:-0}" = 1 ]; then log "would run $name: $*"; return 0; fi
  log "$name: start"; local t0; t0=$(date +%s)
  "$@" >> "$OUT/$name.out" 2>&1; local rc=$?
  log "$name: rc=$rc after $(( ($(date +%s) - t0) / 60 )) min"; return $rc; }
log "queued: 1) VLN DEV rerun (candidate config), 2) mini_cone_3 retest; gate: lock free + load1 < ${LOAD_MAX:-8} for ${QUIET_S:-300} s"
wait_quiet log
run vln env MODEL=gurdy-sft-400 REPAIR_FINAL_PASS=1 scripts/vln_dev_run.sh
wait_quiet log
run retest env IDS=mini_cone_3 ROUNDS=1 RETEST_NAME=retest_1130b scripts/queue_1129_retest.sh
log "done; docker ps: $(docker ps -q 2>/dev/null | wc -l) containers"
}
main "$@"; exit $?
