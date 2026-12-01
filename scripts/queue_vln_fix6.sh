#!/usr/bin/env bash
# QUEUED Gazebo check for the VLN fixes after blind VLN v1 (docs/results/vln_fixes_1201.md). NOT started by the assistant: the
# machine order (user, 2026-12-01) is the humanoid batch, then Gurdy 4.0's B6, then the gurdy3 Gazebo work. Start it when told:
#   nohup scripts/queue_vln_fix6.sh > /tmp/queue_vln_fix6.out 2>&1 &
#   DRY_RUN=1 QUIET_S=0 scripts/queue_vln_fix6.sh      (no Gazebo: the wait + the commands it would run)
# 1) b09_cause: the regression episode b09 with NO fix, detector sighting log on (SIGHTINGS=1) -> why the chair was not confirmed
#    (was it ever a track / a candidate / seen at all after the last leg?).
# 2) fix6: b09 x3 with the fix 6 prep ON (CONFIRM_DWELL_S=2.5 + confirm_candidates) + sightings.
# 3) all_fixes: the whole regression set (22) + the 3 DEV episodes with fixes 1-5 + 6 and CODES_FROM_VERDICTS=1 (DEV-like; NOT a
#    blind claim: a blind claim needs the new suite blind v2).
# Each run waits for the GPU lock free AND load1 < 8 for 5 min (scripts/lib_wait_quiet.sh); vln_eval.sh takes the lock itself.
# Results NOT committed by this queue (reviewed first). Body in main() (INC-20261129-12). Do not edit while it runs.
main() {
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=${OUT:-docs/results/data/vln_fix6_queue}; mkdir -p "$OUT"; LOG=$OUT/queue.log
log() { echo "$(date -u +%T) $*" | tee -a "$LOG"; }
source scripts/lib_wait_quiet.sh
run() {   # run NAME CMD...  (DRY_RUN=1: print only)
  local name=$1; shift
  if [ "${DRY_RUN:-0}" = 1 ]; then log "would run $name: $*"; return 0; fi
  log "$name: start"; local t0; t0=$(date +%s)
  "$@" >> "$OUT/$name.out" 2>&1; local rc=$?
  log "$name: rc=$rc after $(( ($(date +%s) - t0) / 60 )) min"; return $rc; }
BASE="MODEL=gurdy-sft-400 REPAIR_FINAL_PASS=1 PASS_THROUGH=0 LANDMARKS=gt SIGHTINGS=1"
FIX15="stop_goal vocab_phrases via_first strict_handoff avoid_by_code"
TS=$(date -u +%Y%m%d_%H%M%S); R=brain/runs/vln_fix6/$TS
log "queued: b09_cause, fix6 (b09 x3), all_fixes (regression 22 + DEV 3); gate: lock free + load1 < ${LOAD_MAX:-8} for ${QUIET_S:-300} s"
wait_quiet log
run b09_cause env $BASE ONLY=b09 RUN_DIR=$R/b09_cause scripts/vln_eval.sh brain/eval/vln_regression_v1.yaml
for i in 1 2 3; do
  wait_quiet log
  run fix6_$i env $BASE ONLY=b09 CONFIRM_DWELL_S=2.5 VLN_FIXES="confirm_candidates" RUN_DIR=$R/fix6_$i scripts/vln_eval.sh brain/eval/vln_regression_v1.yaml
done
wait_quiet log
run all_fixes_reg env $BASE CONFIRM_DWELL_S=2.5 VLN_FIXES="$FIX15 confirm_candidates" CODES_FROM_VERDICTS=1 RUN_DIR=$R/all_fixes_reg \
  scripts/vln_eval.sh brain/eval/vln_regression_v1.yaml
wait_quiet log
run all_fixes_dev env $BASE CONFIRM_DWELL_S=2.5 VLN_FIXES="$FIX15 confirm_candidates" CODES_FROM_VERDICTS=1 RUN_DIR=$R/all_fixes_dev \
  scripts/vln_eval.sh brain/eval/vln_episodes_dev.yaml
log "done; docker ps: $(docker ps -q 2>/dev/null | wc -l) containers; runs in $R"
}
main "$@"; exit $?
