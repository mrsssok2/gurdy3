#!/usr/bin/env bash
# VLA demo recording night (docs/results/vla_plan.md; PREPARED, not run). ~400 grasp tries in Gazebo lab4_fetch through the existing
# grasp test pipeline (scripts/grasp_test.sh -> scripts/grasp_test.py --record), in CHUNKS of TRIES_PER_CLASS x 5 classes, one fresh
# stack per chunk, each chunk with its own plan seed (gurdy_core.demo_recorder.episode_plan: random offsets within +-5 cm, random
# object yaw for cube / toolbox, all lab4_fetch instances; seeds < 10000 only, the 3 fixed grasp_test offsets excluded).
# Recorded per try: the grasp segment (from the aligned pose to lifted + held) at 10 Hz: wrist + body RGB, arm / finger joints, the
# commanded targets, outcome by sim ground truth. Only successes become demos (offline export, later).
#
# Clock rule (user): everything ends by END_IST (06:45 IST). A chunk starts only if its estimate fits; inside a chunk grasp_test.py
# starts no try past TRY_DEADLINE (END - 15 min, room for the stack to stop). Each chunk: yield to other projects' waiting jobs,
# wait for the lock free + load1 < 8 for 5 min, then grasp_test.sh takes the lock for that chunk.
#   nohup scripts/vla_record_night.sh > /tmp/vla_record_night.out 2>&1 &
#   DRY_RUN=1 [NOW_UTC=...] scripts/vla_record_night.sh       (no Gazebo: the chunk plan + commands + the time check)
# Env: CHUNKS (8), TRIES_PER_CLASS (10), SEED0 (1), OUT_ROOT (datasets/vla_demos_v1, git-ignored), END_UTC (default: the next
#      01:15 UTC = 06:45 IST), EST_TRY_S (75, first estimate; then measured), STARTUP_S (300).
# Body in main() (INC-20261129-12). Do not edit while it runs.

# fits NOW END TRIES EST_TRY_S STARTUP_S -> 0 if a chunk of TRIES tries fits before END (with 15 min stop margin)
fits() { [ $(( $1 + $5 + $3 * $4 + 900 )) -le "$2" ]; }

main() {
set -uo pipefail
cd "$(dirname "$0")/.."
CHUNKS=${CHUNKS:-8}; TPC=${TRIES_PER_CLASS:-10}; SEED0=${SEED0:-1}; OUT_ROOT=${OUT_ROOT:-datasets/vla_demos_v1}
NOW=$(date -u -d "${NOW_UTC:-now}" +%s)
if [ -n "${END_UTC:-}" ]; then END=$(date -u -d "$END_UTC" +%s)
else END=$(date -u -d "$(date -u -d @"$NOW" +%F) 01:15" +%s); [ "$END" -gt "$NOW" ] || END=$(( END + 86400 )); fi
LOGD=${LOG_DIR:-docs/results/data/vla_record}; mkdir -p "$LOGD" "$OUT_ROOT"; LOG=$LOGD/night.log
log() { echo "$(date -u '+%F %T') UTC $*" | tee -a "$LOG"; }
EST=${EST_TRY_S:-75}; STARTUP=${STARTUP_S:-300}; N=$(( TPC * 5 ))
log "plan: $CHUNKS chunks x $N tries (seeds $SEED0..$(( SEED0 + CHUNKS - 1 ))), out $OUT_ROOT, end $(date -u -d @"$END" '+%F %T') UTC (06:45 IST)"
if [ "${DRY_RUN:-0}" = 1 ]; then
  fits "$NOW" "$END" "$N" "$EST" "$STARTUP" && log "dry run: chunk 1 fits now" || log "dry run: chunk 1 does NOT fit before the end"
  log "dry run: would run: scripts/grasp_test.sh vla_rec_<seed> -- --record $OUT_ROOT/chunk_<seed> --plan-seed <seed> --tries $TPC --deadline-utc '<END-15min>'"
  return 0
fi
source scripts/lib_wait_quiet.sh
source scripts/lib_yield.sh
local i seed t0 dt done_n=0 empty=0 tryd
tryd=$(date -u -d @$(( END - 900 )) '+%Y-%m-%dT%H:%M')   # no space: grasp_test.sh word-splits its args (INC-20261202-04)
for i in $(seq 0 $(( CHUNKS - 1 ))); do
  seed=$(( SEED0 + i ))
  yield_wait log
  wait_quiet log
  NOW=$(date +%s)
  if ! fits "$NOW" "$END" "$N" "$EST" "$STARTUP"; then log "chunk seed $seed would not end by 06:45 IST (est $EST s/try): stopping"; break; fi
  log "chunk seed $seed: start (est $EST s/try)"; t0=$(date +%s)
  GRASP_SUMMARY="$LOGD/grasp_summary.txt" GRASP_TIMEOUT=$(( END - NOW - 300 )) scripts/grasp_test.sh vla_rec_$seed -- --record "$OUT_ROOT/chunk_$seed" --plan-seed "$seed" \
    --tries "$TPC" --deadline-utc "$tryd" >> "$LOGD/chunk_$seed.out" 2>&1
  dt=$(( $(date +%s) - t0 ))
  local n ok
  n=$(ls -d "$OUT_ROOT/chunk_$seed"/[0-9]*_* 2>/dev/null | wc -l)
  ok=$(grep -l '"success": true' "$OUT_ROOT/chunk_$seed"/*/meta.json 2>/dev/null | wc -l)
  done_n=$(( done_n + n ))
  log "chunk seed $seed: $n tries recorded, $ok successes, $(( dt / 60 )) min"
  if [ "$n" -gt 0 ]; then EST=$(( (dt - STARTUP) / n )); [ "$EST" -ge 30 ] || EST=30; empty=0
  else empty=$(( empty + 1 )); [ "$empty" -ge 2 ] && { log "2 chunks in a row recorded nothing: stopping"; break; }; fi
done
log "done: $done_n tries recorded in $OUT_ROOT; successes: $(grep -l '"success": true' "$OUT_ROOT"/chunk_*/*/meta.json 2>/dev/null | wc -l)"
}
[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }
