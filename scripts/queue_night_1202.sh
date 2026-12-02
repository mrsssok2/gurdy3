#!/usr/bin/env bash
# Night 2026-12-02 -> 03 (user re-plan 20:40 IST): VLA a day earlier.
#   0. wait: yield + lock free + load1 < 8 for 5 min (the humanoid's v7 evals hold the lock until ~23:00 IST)
#   1. VLA 1-chunk SMOKE (10 tries, seed 9000, same pass criteria: gurdy_core.demo_recorder.SMOKE_*), must end by SMOKE_END_UTC
#      (21:45 UTC = 03:15 IST) so blind v3 can still start by 04:00 IST
#   2. blind VLN v3 GAZEBO = scripts/queue_vln_blind_v3.sh UNCHANGED (frozen CONFIG=v2, suite sha checked, latest start 22:30 UTC =
#      04:00 IST; if it is too late it waits for 11:00 IST itself: then this chain goes on to 3 without waiting for it)
#   3. ONLY if the smoke PASSED: VLA recording chunks (seeds 1..) until NIGHT_END_UTC (01:15 UTC = 06:45 IST; no chunk starts that
#      cannot end by then)
# Results not auto-committed.   nohup scripts/queue_night_1202.sh > /tmp/queue_night_1202.out 2>&1 &     DRY_RUN=1 = plan only.
# Body in main() (INC-20261129-12). Do not edit while it runs.

main() {
set -uo pipefail
cd "$(dirname "$0")/.."
SMOKE_END_UTC=${SMOKE_END_UTC:-2026-12-02 21:45}; BLIND_LATEST_UTC=${BLIND_LATEST_UTC:-2026-12-02 22:30}
NIGHT_END_UTC=${NIGHT_END_UTC:-2026-12-03 01:15}
LOGD=${LOG_DIR:-docs/results/data/night_1202}; mkdir -p "$LOGD"; LOG=$LOGD/queue.log
SMOKE_OUT=${SMOKE_OUT:-datasets/vla_smoke_1202}
log() { echo "$(date -u '+%F %T') UTC $*" | tee -a "$LOG"; }
log "plan: smoke must end by $SMOKE_END_UTC UTC; blind v3 latest start $BLIND_LATEST_UTC UTC (frozen queue); chunks end $NIGHT_END_UTC UTC, only on a smoke PASS"
[ "${DRY_RUN:-0}" = 1 ] && return 0
source scripts/lib_wait_quiet.sh
source scripts/lib_yield.sh
yield_wait log
wait_quiet log
# 1. smoke
CHUNKS=1 TRIES_PER_CLASS=2 SEED0=9000 END_UTC="$SMOKE_END_UTC" OUT_ROOT="$SMOKE_OUT" LOG_DIR="$LOGD/smoke" scripts/vla_record_night.sh >> "$LOG" 2>&1
log "smoke run rc=$?"
local smoke=FAIL
scripts/vla_smoke_verdict.py "$SMOKE_OUT" --json "$LOGD/smoke_verdict.json" >> "$LOG" 2>&1 && smoke=PASS
log "smoke verdict: $smoke ($LOGD/smoke_verdict.json)"
# 2. blind v3, frozen queue script unchanged; follow its log to see whether it starts tonight
local BQ=docs/results/data/vln_blind_v3_queue/queue.log n0 bpid
n0=$(wc -l < "$BQ" 2>/dev/null || echo 0)
LATEST_START_UTC="$BLIND_LATEST_UTC" nohup scripts/queue_vln_blind_v3.sh >> /tmp/queue_vln_blind_v3.out 2>&1 &
bpid=$!
log "blind v3 queue started (pid $bpid)"
while kill -0 "$bpid" 2>/dev/null; do
  if tail -n +$(( n0 + 1 )) "$BQ" 2>/dev/null | grep -q "too late to end by 06:45 IST"; then
    log "blind v3 deferred to 11:00 IST by its own rule (pid $bpid keeps waiting); going on"; break
  fi
  sleep 30
done
kill -0 "$bpid" 2>/dev/null || log "blind v3 queue finished: $(tail -n +$(( n0 + 1 )) "$BQ" 2>/dev/null | grep -E 'rc=|not starting' | tail -1)"
# 3. VLA chunks only after a PASS
if [ "$smoke" != PASS ]; then log "smoke did not pass: no VLA recording chunks tonight"; return 1; fi
END_UTC="$NIGHT_END_UTC" SEED0=1 LOG_DIR="$LOGD/night" scripts/vla_record_night.sh >> "$LOG" 2>&1
log "VLA chunks rc=$?; done"
}
[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }
