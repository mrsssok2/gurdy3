#!/usr/bin/env bash
# VLA recording, user decision 2026-12-02 (c): (1) 1-chunk ROS SMOKE (10 tries = 2 per class, seed 9000) not before SMOKE_START_UTC
# (Dec 3 11:30 UTC = 17:00 IST), must end by SMOKE_END_UTC (13:30 UTC = 19:00 IST); vla_record_night.sh waits for the lock free +
# load1 < 8 (Gurdy 4.0's batch first) and starts nothing that cannot end in time. (2) verdict by scripts/vla_smoke_verdict.py
# (criteria fixed before the run: gurdy_core.demo_recorder.SMOKE_*). (3) ONLY if it passes: the full night not before NIGHT_START_UTC
# (16:30 UTC = 22:00 IST) -> 06:45 IST (vla_record_night.sh default end). Results not auto-committed.
#   nohup scripts/queue_vla_smoke_night.sh > /tmp/queue_vla_smoke_night.out 2>&1 &
# Body in main() (INC-20261129-12). Do not edit while it runs.

# wait_until EPOCH_S [NOW_FN]: sleep until then (minute steps)
wait_until() { while [ "$(date +%s)" -lt "$1" ]; do sleep 60; done; }

main() {
set -uo pipefail
cd "$(dirname "$0")/.."
S0=$(date -u -d "${SMOKE_START_UTC:-2026-12-03 11:30}" +%s); SE=${SMOKE_END_UTC:-2026-12-03 13:30}
N0=$(date -u -d "${NIGHT_START_UTC:-2026-12-03 16:30}" +%s)
LOGD=${LOG_DIR:-docs/results/data/vla_queue}; mkdir -p "$LOGD"; LOG=$LOGD/queue.log
SMOKE_OUT=${SMOKE_OUT:-datasets/vla_smoke_1203}
log() { echo "$(date -u '+%F %T') UTC $*" | tee -a "$LOG"; }
log "queue start: smoke >= $(date -u -d @"$S0" '+%F %T') UTC, ends by $SE UTC; night >= $(date -u -d @"$N0" '+%F %T') UTC only if the smoke passes"
[ "${DRY_RUN:-0}" = 1 ] && { log "dry run: stop"; return 0; }
wait_until "$S0"
CHUNKS=1 TRIES_PER_CLASS=2 SEED0=9000 END_UTC="$SE" OUT_ROOT="$SMOKE_OUT" LOG_DIR="$LOGD/smoke" scripts/vla_record_night.sh >> "$LOG" 2>&1
log "smoke done (rc $?)"
if scripts/vla_smoke_verdict.py "$SMOKE_OUT" --json "$LOGD/smoke_verdict.json" >> "$LOG" 2>&1; then
  log "smoke PASS -> full night"
else
  log "smoke FAIL (see smoke_verdict.json): full night NOT started"; return 1
fi
wait_until "$N0"
scripts/vla_record_night.sh >> "$LOG" 2>&1
log "night done (rc $?)"
}
[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }
