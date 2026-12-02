#!/usr/bin/env bash
# Follow-on to scripts/queue_night_1202.sh (user decision 2026-12-02 ~22:45 IST, after INC-20261202-06: the first smoke recorded
# rows on WALL time and fails frame fill). Runs from the MAIN checkout after the chain (AFTER_PID) has exited:
#   1. main must be clean; fast-forward main to vla-pack (recorder fix on sim time + VLA pack code)
#   2. re-smoke: 10 tries, seed 9001, SAME criteria (gurdy_core.demo_recorder.SMOKE_*), must end by SMOKE_END_UTC
#   3. ONLY on PASS: VLA recording chunks until NIGHT_END_UTC (01:15 UTC = 06:45 IST)
#   4. VLA Vast pack from the selected episodes (scripts/vla_vast.sh pack -> ~/vast_upload/vla_v1/)
#   5. the v3.4 laptop latency bench (behind everything tonight; yields to other projects' waiting jobs)
# Results not auto-committed.  nohup scripts/queue_vla_after_blind_1202.sh > /tmp/queue_vla_after_blind_1202.out 2>&1 &
# Body in main() (INC-20261129-12). Do not edit while it runs.

main() {
set -uo pipefail
local MAIN=${MAIN_DIR:-$HOME/projects/gurdy3}
AFTER_PID=${AFTER_PID:-345451}; SMOKE_END_UTC=${SMOKE_END_UTC:-2026-12-03 00:00}; NIGHT_END_UTC=${NIGHT_END_UTC:-2026-12-03 01:15}
LOGD=${LOG_DIR:-$MAIN/docs/results/data/night_1202}; mkdir -p "$LOGD"; LOG=$LOGD/after_blind.log
log() { echo "$(date -u '+%F %T') UTC $*" | tee -a "$LOG"; }
log "plan: after pid $AFTER_PID: ff main to vla-pack, re-smoke (ends by $SMOKE_END_UTC UTC), chunks end $NIGHT_END_UTC UTC only on PASS, pack, bench"
[ "${DRY_RUN:-0}" = 1 ] && return 0
tail --pid="$AFTER_PID" -f /dev/null
log "chain pid $AFTER_PID exited"
cd "$MAIN" || return 1
[ -z "$(git status --porcelain --untracked-files=no)" ] || { log "main has modified tracked files: stop"; return 1; }
git merge --ff-only vla-pack >> "$LOG" 2>&1 || { log "fast-forward to vla-pack FAILED: stop"; return 1; }
log "main at $(git rev-parse --short HEAD)"
CHUNKS=1 TRIES_PER_CLASS=2 SEED0=9001 END_UTC="$SMOKE_END_UTC" OUT_ROOT=datasets/vla_smoke_1202b LOG_DIR="$LOGD/smoke_b" \
  scripts/vla_record_night.sh >> "$LOG" 2>&1
local smoke=FAIL
scripts/vla_smoke_verdict.py datasets/vla_smoke_1202b --json "$LOGD/smoke_b_verdict.json" >> "$LOG" 2>&1 && smoke=PASS
log "re-smoke verdict: $smoke"
if [ "$smoke" = PASS ]; then
  END_UTC="$NIGHT_END_UTC" SEED0=1 LOG_DIR="$LOGD/night" scripts/vla_record_night.sh >> "$LOG" 2>&1
  log "VLA chunks done (rc $?)"
else
  log "re-smoke did not pass: no VLA recording chunks"
fi
nice -n 19 scripts/vla_vast.sh pack datasets/vla_demos_v1 datasets/vla_smoke_1202b >> "$LOG" 2>&1; log "pack rc=$?"
source scripts/lib_yield.sh; yield_wait log
scripts/p9b_v34_vast.sh bench > docs/results/data/p9b_v34/bench.out 2>&1; log "v3.4 bench rc=$?"
}
[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }
