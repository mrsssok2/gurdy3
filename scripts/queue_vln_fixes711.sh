#!/usr/bin/env bash
# QUEUED Gazebo check of VLN fixes 7-11 after blind VLN v2 (docs/results/vln_blind_v2_rootcause.md, INC-20261201-06..09): ONE run of
# the regression set brain/eval/vln_regression_v2.yaml (the spent blind v2 suite: DEV-like, NOT a blind claim) with the blind v2
# config (gurdy-sft-400 + keyword fallback + repair, pass-through off, landmarks gt, fixes 1-5, CODES_FROM_VERDICTS=1) PLUS fixes
# 7-11 and record_accepted (raw model output of accepted plans in each episode + the report). Fix 8 (door hysteresis) can only be
# seen here: the offline mock has no pose noise at the doors.
# Machine order (user, 2026-12-01): YOLO v3.3 retrain -> scripts/queue_vln_fix6.sh -> scripts/queue_needed_scans.sh (speed worktree)
# -> THIS. It waits for AFTER_PID (the needed-scans queue) to exit, then for the GPU lock free AND load1 < 8 for 5 min
# (scripts/lib_wait_quiet.sh); vln_eval.sh takes the lock itself. Results NOT committed by this queue (reviewed first).
#   AFTER_PID=<needed-scans queue pid> nohup scripts/queue_vln_fixes711.sh > /tmp/queue_vln_fixes711.out 2>&1 &
#   DRY_RUN=1 scripts/queue_vln_fixes711.sh      (no wait, no Gazebo: the command it would run)
# Body in main() (INC-20261129-12). Do not edit while it runs.
main() {
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=${OUT:-docs/results/data/vln_fixes711_queue}; mkdir -p "$OUT"; LOG=$OUT/queue.log
log() { echo "$(date -u +%T) $*" | tee -a "$LOG"; }
source scripts/lib_wait_quiet.sh
source scripts/lib_yield.sh          # INC-20261201-13: let another project's waiting job go first (YIELD_PID / YIELD_LOG / YIELD_LINE)
FIX15="stop_goal vocab_phrases via_first strict_handoff avoid_by_code"
FIX711="goal_role room_hysteresis nav_lexicon passing_after_goal quiet_repair record_accepted"
TS=$(date -u +%Y%m%d_%H%M%S); R=brain/runs/vln_fixes711/$TS
CMD=(env MODEL=gurdy-sft-400 REPAIR_FINAL_PASS=1 PASS_THROUGH=0 LANDMARKS=gt VLN_FIXES="$FIX15 $FIX711" CODES_FROM_VERDICTS=1
     RUN_DIR=$R/reg_v2 scripts/vln_eval.sh brain/eval/vln_regression_v2.yaml)
if [ "${DRY_RUN:-0}" = 1 ]; then log "would (after pid ${AFTER_PID:-none} + wait_quiet): ${CMD[*]}"; return 0; fi
if [ -n "${AFTER_PID:-}" ]; then
  log "waiting for pid $AFTER_PID to exit ($(ps -o args= -p "$AFTER_PID" 2>/dev/null || echo gone))"
  tail --pid="$AFTER_PID" -f /dev/null; log "pid $AFTER_PID exited"
fi
log "commit $(git rev-parse --short HEAD); gate: lock free + load1 < ${LOAD_MAX:-8} for ${QUIET_S:-300} s"
yield_wait log
wait_quiet log
log "reg_v2 fixes 1-5 + 7-11: start"; t0=$(date +%s)
"${CMD[@]}" >> "$OUT/reg_v2.out" 2>&1; rc=$?
log "reg_v2: rc=$rc after $(( ($(date +%s) - t0) / 60 )) min; report $R/reg_v2/report.md"
log "done; docker ps: $(docker ps -q 2>/dev/null | wc -l) containers"
}
main "$@"; exit $?
