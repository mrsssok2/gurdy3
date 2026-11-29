#!/usr/bin/env bash
# 2026-11-29 queued batch (one GPU-lock hold for the whole batch; waits while another project holds it):
#   1) colcon build --symlink-install in sim_moveit (the fetch stack's image) after the phase12-int merge
#   2) targeted fetch retest of the overnight_1128 failures + the toolbox tries, with today's fixes
#      (agent server gate INC-20261129-02, detector ttl 60 s INC-20261129-03, det_v32_s):
#      small_box_1 mini_cone_1 mini_cone_3 mini_toolbox_1 mini_toolbox_2 mini_toolbox_3 (same plan placements as overnight_1128)
#      -> docs/results/data/retest_1129 + docs/results/retest_1129.md, NOT committed (NO_COMMIT=1).
#   nohup scripts/queue_1129_retest.sh > /tmp/queue_1129_retest.out 2>&1 &
#   DRY_RUN=1 scripts/queue_1129_retest.sh      (no lock, no Docker: prints the commands)
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=docs/results/data/retest_1129; mkdir -p "$OUT"
LOG=$OUT/queue.log
log() { echo "$(date -u +%T) $*" | tee -a "$LOG"; }
IDS="small_box_1 mini_cone_1 mini_cone_3 mini_toolbox_1 mini_toolbox_2 mini_toolbox_3"
BUILD=(docker compose --profile moveit run --rm -T --name gurdy3_build_1129 sim_moveit bash -c 'cd ~/gurdy2/ros2_ws && colcon build --symlink-install')
if [ "${DRY_RUN:-0}" = 1 ]; then
  echo "would: gpu_lock_acquire gurdy3:queue_1129_retest; ${BUILD[*]}; ONLY=\"$IDS\" SKIP_CONE=1 NO_COMMIT=1 SUMMARY_MD=docs/results/retest_1129.md scripts/overnight_1128.sh --out $OUT"
  exit 0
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
log "2) targeted fetch retest: $IDS"
ONLY="$IDS" SKIP_CONE=1 NO_COMMIT=1 SUMMARY_MD=docs/results/retest_1129.md scripts/overnight_1128.sh --out "$OUT" >> "$OUT/retest.out" 2>&1
log "2) retest rc=$? (summary docs/results/retest_1129.md; NOT committed)"
log "done; docker ps: $(docker ps -q | wc -l) containers"
