#!/usr/bin/env bash
# DEV Gazebo check of search scans "needed" vs "full" (docs/results/speed_behaviour_1130.md, "DEV Gazebo check plan"; branch
# speed-behaviour, NOT merged). Machine order (user, 2026-12-01): blind v2 -> Gurdy 4.0 red-team v2 -> scripts/queue_vln_fix6.sh
# (main checkout) -> THIS. It first waits for the fix 6 queue to exit (AFTER_PID), then for the GPU lock free AND load1 < 8 for
# 5 min (scripts/lib_wait_quiet.sh) before every round; scripts/queue_1129_retest.sh takes the lock itself (colcon build + tries).
# Rounds, interleaved so machine load hits both modes alike: full r1, needed r1, full r2, needed r2; each = mini_cone_3 +
# mini_toolbox_3 (fresh stack per try, GT graded, sightings + GT track on). Compare: search time (sim s), find outcome by GT.
# Output docs/results/data/needed_scans_{full,needed}_rK + docs/results/needed_scans_*.md, NOT committed (reviewed first).
#   AFTER_PID=<queue_vln_fix6 pid> nohup scripts/queue_needed_scans.sh > /tmp/queue_needed_scans.out 2>&1 &
#   DRY_RUN=1 scripts/queue_needed_scans.sh      (no wait, no Gazebo: the commands it would run)
# Body in main() (INC-20261129-12). Do not edit while it runs.
main() {
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=${OUT:-docs/results/data/needed_scans_queue}; mkdir -p "$OUT"; LOG=$OUT/queue.log
log() { echo "$(date -u +%T) $*" | tee -a "$LOG"; }
source scripts/lib_wait_quiet.sh
IDS=${IDS:-"mini_cone_3 mini_toolbox_3"}
if [ "${DRY_RUN:-0}" != 1 ] && [ -n "${AFTER_PID:-}" ]; then
  log "waiting for pid $AFTER_PID to exit ($(ps -o args= -p "$AFTER_PID" 2>/dev/null || echo gone))"
  tail --pid="$AFTER_PID" -f /dev/null; log "pid $AFTER_PID exited"
fi
for k in 1 2; do
  for mode in full needed; do
    extra=""; [ "$mode" = needed ] && extra="--search-scan needed"
    name=needed_scans_${mode}_r$k
    if [ "${DRY_RUN:-0}" = 1 ]; then
      log "would: wait_quiet; FETCH_EXTRA_ADD=\"$extra\" IDS=\"$IDS\" ROUNDS=1 RETEST_NAME=$name scripts/queue_1129_retest.sh"; continue
    fi
    wait_quiet log
    log "$name: start"; t0=$(date +%s)
    FETCH_EXTRA_ADD="$extra" IDS="$IDS" ROUNDS=1 RETEST_NAME=$name scripts/queue_1129_retest.sh >> "$OUT/$name.out" 2>&1; rc=$?
    log "$name: rc=$rc after $(( ($(date +%s) - t0) / 60 )) min"
  done
done
log "done; docker ps: $(docker ps -q 2>/dev/null | wc -l) containers"
}
main "$@"; exit $?
