#!/usr/bin/env bash
# QUEUED blind VLN v3 GAZEBO run (user, 2026-12-02): CONFIG=v2 = the blind v2 config as decided 2026-12-01 (gurdy-sft-400 + keyword
# fallback + repair_final_pass, pass-through off, landmarks gt, VLN fixes 1-5, CODES_FROM_VERDICTS=1; recorded in frozen.json by
# scripts/vln_blind_run.sh). Suite brain/eval/blind/vln_blind_v3.yaml (independent coach chat, e0f129a): its sha256 is checked
# here and NEVER opened by this script.
# Order: waits for AFTER_PID (the needed-scans queue, speed worktree) to exit, lets another project's waiting job go first
# (lib_yield), then waits for the GPU lock free + load1 < 8 for 5 min (lib_wait_quiet). Then the clock rule (user):
#   start only if the run can end by 06:45 IST (Gurdy 4.0's LLM runs start 07:00): latest start LATEST_START_UTC
#   (2026-12-02 22:30 UTC = 04:00 IST; estimate 124 min = blind v2's 109 min x 25/22 episodes, + ~30 % margin = 160 min);
#   otherwise not before NOT_BEFORE_UTC (2026-12-03 05:30 UTC = 11:00 IST), then the same gates again.
# vln_blind_run.sh is called with QUIET_S=0 (this queue already waited) and takes the lock itself. Results NOT committed.
#   AFTER_PID=2536 nohup scripts/queue_vln_blind_v3.sh > /tmp/queue_vln_blind_v3.out 2>&1 &
#   DRY_RUN=1 [NOW_UTC="2026-12-02 23:00"] scripts/queue_vln_blind_v3.sh   (no wait, no Gazebo: the decision + the command)
# Body in main() (INC-20261129-12). Do not edit while it runs.
SUITE_SHA=4939f32f7dc81111203bc8135f672472d2f6abe4e2f799998e3718c6756ad9ea

# decide NOW_EPOCH LATEST_EPOCH NOT_BEFORE_EPOCH -> run | wait_morning | run_morning
decide() {
  if [ "$1" -le "$2" ]; then echo run
  elif [ "$1" -lt "$3" ]; then echo wait_morning
  else echo run_morning; fi
}

main() {
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=${OUT:-docs/results/data/vln_blind_v3_queue}; mkdir -p "$OUT"; LOG=$OUT/queue.log
log() { echo "$(date -u +%F' '%T) UTC $*" | tee -a "$LOG"; }
SUITE=brain/eval/blind/vln_blind_v3.yaml
LATEST=$(date -u -d "${LATEST_START_UTC:-2026-12-02 22:30}" +%s); MORNING=$(date -u -d "${NOT_BEFORE_UTC:-2026-12-03 05:30}" +%s)
CMD=(env CONFIG=v2 QUIET_S=0 scripts/vln_blind_run.sh "$SUITE" vln_blind_v3)
sha=$(sha256sum "$SUITE" | cut -d' ' -f1)
[ "$sha" = "$SUITE_SHA" ] || { log "suite sha256 MISMATCH (${sha:0:12}): not queuing"; return 1; }
log "suite sha256 OK (${SUITE_SHA:0:12}); latest start $(date -u -d @"$LATEST" +%F' '%T) UTC, else not before $(date -u -d @"$MORNING" +%F' '%T) UTC"
if [ "${DRY_RUN:-0}" = 1 ]; then
  now=$(date -u -d "${NOW_UTC:-now}" +%s); log "dry run: decision $(decide "$now" "$LATEST" "$MORNING"); would run: ${CMD[*]}"; return 0
fi
source scripts/lib_wait_quiet.sh
source scripts/lib_yield.sh
if [ -n "${AFTER_PID:-}" ]; then
  log "waiting for pid $AFTER_PID to exit ($(ps -o args= -p "$AFTER_PID" 2>/dev/null || echo gone))"
  tail --pid="$AFTER_PID" -f /dev/null; log "pid $AFTER_PID exited"
fi
while :; do
  yield_wait log
  wait_quiet log
  d=$(decide "$(date +%s)" "$LATEST" "$MORNING")
  case $d in
    run|run_morning) break ;;
    wait_morning) log "too late to end by 06:45 IST: waiting until $(date -u -d @"$MORNING" +%F' '%T) UTC (11:00 IST)"
                  sleep $(( MORNING - $(date +%s) )) ;;
  esac
done
[ -z "$(git status --porcelain --untracked-files=no)" ] || { log "tracked files modified: not starting (vln_blind_run.sh would refuse too)"; return 1; }
log "blind v3 ($d): start, commit $(git rev-parse --short HEAD)"; t0=$(date +%s)
"${CMD[@]}" >> "$OUT/blind_v3.out" 2>&1; rc=$?
log "blind v3: rc=$rc after $(( ($(date +%s) - t0) / 60 )) min; brief = brain/runs/vln_blind/vln_blind_v3_*/brief.txt"
log "done; docker ps: $(docker ps -q 2>/dev/null | wc -l) containers"
}
[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }
