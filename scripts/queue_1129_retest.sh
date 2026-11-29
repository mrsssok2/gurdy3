#!/usr/bin/env bash
# 2026-11-29 queued batch (one GPU-lock hold for the whole batch; waits while another project holds it):
#   1) colcon build --symlink-install in sim_moveit (the fetch stack's image)
#   2) targeted fetch retest(s) of plan placements with today's fixes, ROUNDS x (one fresh output dir per round):
#      IDS (default: the 6 of retest_1129), RETEST_NAME (default retest_1129; NOT "NAME": WSL sets NAME to the hostname) -> docs/results/data/RETEST_NAME[_rK] + docs/results/RETEST_NAME[_rK].md,
#      NOT committed (NO_COMMIT=1). GT poses over time are recorded per try (scripts/gt_track.py, GT_TRACK=1 default).
#   nohup scripts/queue_1129_retest.sh > /tmp/queue_1129_retest.out 2>&1 &
#   IDS="mini_cone_3 mini_toolbox_3" ROUNDS=2 RETEST_NAME=retest_1129b nohup scripts/queue_1129_retest.sh > /tmp/queue_1129b.out 2>&1 &
#   DRY_RUN=1 scripts/queue_1129_retest.sh      (no lock, no Docker: prints the commands)
# Body in main() (INC-20261129-12): bash reads a script by byte offset while it runs, so an edit to this file during a run made
# the running copy execute garbage; a function body is parsed completely before it starts. Do not edit while it runs anyway.
main() {
set -uo pipefail
cd "$(dirname "$0")/.."
RETEST_NAME=${RETEST_NAME:-retest_1129}; ROUNDS=${ROUNDS:-1}
IDS=${IDS:-"small_box_1 mini_cone_1 mini_cone_3 mini_toolbox_1 mini_toolbox_2 mini_toolbox_3"}
outdir() { if [ "$ROUNDS" -gt 1 ]; then echo "docs/results/data/${RETEST_NAME}_r$1"; else echo "docs/results/data/$RETEST_NAME"; fi; }
summary() { if [ "$ROUNDS" -gt 1 ]; then echo "docs/results/${RETEST_NAME}_r$1.md"; else echo "docs/results/$RETEST_NAME.md"; fi; }
OUT=$(outdir 1); mkdir -p "$OUT"
LOG=$OUT/queue.log
log() { echo "$(date -u +%T) $*" | tee -a "$LOG"; }
BUILD=(docker compose --profile moveit run --rm -T --name gurdy3_build_1129 sim_moveit bash -c 'cd ~/gurdy2/ros2_ws && colcon build --symlink-install')
if [ "${DRY_RUN:-0}" = 1 ]; then
  echo "would: gpu_lock_acquire gurdy3:queue_1129_retest; ${BUILD[*]}"
  for k in $(seq "$ROUNDS"); do echo "would: ONLY=\"$IDS\" SKIP_CONE=1 NO_COMMIT=1 SUMMARY_MD=$(summary $k) scripts/overnight_1128.sh --out $(outdir $k)"; done
  rmdir "$OUT" 2>/dev/null; exit 0
fi
log "queued: waiting for the GPU lock ($(scripts/gpu_lock.sh status))"
source scripts/gpu_lock.sh && gpu_lock_acquire "gurdy3:queue_1129_retest" || { log "could not take the GPU lock"; exit 1; }
log "GPU lock taken"
if docker ps -q | grep -q .; then log "docker ps not empty: not starting"; docker ps --format '  {{.Names}}' | tee -a "$LOG"; exit 1; fi
log "1) colcon build (sim_moveit)"
t0=$(date +%s)
"${BUILD[@]}" > "$OUT/colcon_build.log" 2>&1; rc=$?
log "1) colcon build rc=$rc after $(( ($(date +%s) - t0) / 60 )) min ($(grep -E 'Summary:|packages finished|failed' "$OUT/colcon_build.log" | tail -2 | tr '\n' ' '))"
[ $rc -eq 0 ] || { log "build FAILED: retest not started"; exit 1; }
for k in $(seq "$ROUNDS"); do
  o=$(outdir "$k"); mkdir -p "$o"
  log "2) targeted fetch retest round $k/$ROUNDS: $IDS -> $o"
  ONLY="$IDS" SKIP_CONE=1 NO_COMMIT=1 SUMMARY_MD=$(summary "$k") scripts/overnight_1128.sh --out "$o" >> "$o/retest.out" 2>&1
  log "2) round $k rc=$? (summary $(summary "$k"); NOT committed)"
done
log "done; docker ps: $(docker ps -q | wc -l) containers"
}
main "$@"; exit $?
