#!/usr/bin/env bash
# Needed-scans RE-RUN (2026-12-02): the 2026-12-01 rounds were invalid, detector_node died at launch in every try (INC-20261202-01:
# det_v32_s.onnx missing in this worktree; now copied, sha256 checked here before every round, and overnight_1128.sh refuses to start
# without it). Same 8 tries (mini_cone_3 + mini_toolbox_3, full vs needed x2, interleaved), plus --search-detector-check in BOTH
# modes (a search without detector frames says so instead of 'not found'). Starts no earlier than NOT_BEFORE_UTC (default 16:30 UTC =
# 22:00 IST: the lock is the humanoid's in the day), then per round: yield (lib_yield.sh) + lock free and load1 < 8 for 5 min.
# Results NOT committed (reviewed first).
#   nohup scripts/queue_needed_scans_c.sh > /tmp/queue_needed_scans_c.out 2>&1 &
#   RUNS (default "full_r3 needed_r3 full_r4 needed_r4"); DRY_RUN=1 = print only. Body in main() (INC-20261129-12). Do not edit while it runs.
# round_fits NOW END EST -> 0 if a round of EST s started now ends by END (END 0 = no limit)
round_fits() { [ "$2" -eq 0 ] || [ $(( $1 + $3 )) -le "$2" ]; }

main() {
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=${OUT:-docs/results/data/needed_scans_queue}; mkdir -p "$OUT"; LOG=$OUT/queue_c.log
log() { echo "$(date -u +'%F %T') $*" | tee -a "$LOG"; }
source scripts/lib_wait_quiet.sh
source scripts/lib_yield.sh
IDS=${IDS:-"mini_cone_3 mini_toolbox_3"}
RUNS=${RUNS:-"full_r3 needed_r3 full_r4 needed_r4"}
DET=models/detector/det_v32_s.onnx
DET_SHA=${DET_SHA:-8388d20fb689665099de66cb537d5133edcf6265f9e9cd7596fe4c086987408a}
NOT_BEFORE_UTC=${NOT_BEFORE_UTC:-"$(date -u +%F) 16:30"}
nb=$(date -u -d "$NOT_BEFORE_UTC" +%s) || { log "bad NOT_BEFORE_UTC $NOT_BEFORE_UTC"; return 2; }
# NOT_AFTER_UTC (default none): no round starts unless it ends by then (EST_ROUND_S, 3600 first, then the longest measured round)
na=0; [ -n "${NOT_AFTER_UTC:-}" ] && { na=$(date -u -d "$NOT_AFTER_UTC" +%s) || { log "bad NOT_AFTER_UTC"; return 2; }; }
est=${EST_ROUND_S:-3600}
log "queue_needed_scans_c: runs $RUNS; ids $IDS; not before $NOT_BEFORE_UTC UTC; must end by ${NOT_AFTER_UTC:-(no limit)} UTC; +--search-detector-check"
if [ "${DRY_RUN:-0}" != 1 ]; then
  while [ "$(date +%s)" -lt "$nb" ]; do sleep 60; done
  log "start time reached"
fi
local run mode k extra name t0 rc
for run in $RUNS; do
  mode=${run%_r*}; k=${run##*_r}
  case "$mode" in full|needed) ;; *) log "bad run $run"; return 2 ;; esac
  extra="--search-detector-check"; [ "$mode" = needed ] && extra="--search-scan needed --search-detector-check"
  name=needed_scans_${mode}_r$k
  if [ "${DRY_RUN:-0}" = 1 ]; then
    log "would: yield_wait; wait_quiet; check $DET sha; FETCH_EXTRA_ADD=\"$extra\" IDS=\"$IDS\" ROUNDS=1 RETEST_NAME=$name scripts/queue_1129_retest.sh"; continue
  fi
  yield_wait log
  wait_quiet log
  if ! round_fits "$(date +%s)" "$na" "$est"; then log "$name would not end by $NOT_AFTER_UTC UTC (est $est s): stopping"; break; fi
  if [ "$(sha256sum "$DET" 2>/dev/null | cut -d' ' -f1)" != "$DET_SHA" ]; then log "$DET missing or wrong sha256: stop"; return 3; fi
  log "$name: start"; t0=$(date +%s)
  FETCH_EXTRA_ADD="$extra" IDS="$IDS" ROUNDS=1 RETEST_NAME=$name scripts/queue_1129_retest.sh >> "$OUT/$name.out" 2>&1; rc=$?
  log "$name: rc=$rc after $(( ($(date +%s) - t0) / 60 )) min"
  [ $(( $(date +%s) - t0 )) -gt "$est" ] && est=$(( $(date +%s) - t0 ))
done
log "done; docker ps: $(docker ps -q 2>/dev/null | wc -l) containers"
}
[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }
