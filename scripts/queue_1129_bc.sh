#!/usr/bin/env bash
# 2026-11-29: re-run ONLY blocks b) VLN dev run + c) VLM eval of overnight_1129 (both lost to rc=126, INC-20261129-07).
# Waits behind other projects (Gurdy 4.0's claw chain): never touches the lock holder; starts only after the lock has been FREE for
# SETTLE_S (600) in a row (a chain that releases between its items keeps it), then scripts/overnight_1129.sh takes the lock itself
# (blocking) for the whole batch. Results: docs/results/data/overnight_1129_bc + docs/results/overnight_1129_bc.md, committed + pushed.
#   nohup scripts/queue_1129_bc.sh > /tmp/queue_1129_bc.out 2>&1 &
#   DRY_RUN=1 SETTLE_S=0 scripts/queue_1129_bc.sh      (no lock wait, overnight_1129 DRY stubs)
#   VLN only (after INC-20261129-09): SKIP_VLM=1 OUT=docs/results/data/overnight_1129_vln SUMMARY_MD=docs/results/overnight_1129_vln.md \
#     COMMIT_TITLE="..." nohup scripts/queue_1129_bc.sh > /tmp/queue_1129_vln.out 2>&1 &
# Body in main() (INC-20261129-12): bash reads a script by byte offset while it runs, so an edit to this file during a run made
# the running copy execute garbage; a function body is parsed completely before it starts. Do not edit while it runs anyway.
main() {
set -uo pipefail
cd "$(dirname "$0")/.."
SETTLE_S=${SETTLE_S:-600}; OUT=${OUT:-docs/results/data/overnight_1129_bc}
log() { echo "$(date -u +%T) queue_1129_bc: $*"; }
free_since=""; last=0
while [ "${DRY_RUN:-0}" != 1 ]; do
  st=$(scripts/gpu_lock.sh status)
  now=$(date +%s)
  if [ "$st" = free ]; then
    [ -n "$free_since" ] || { free_since=$now; log "lock free, settling ${SETTLE_S} s"; }
    [ $(( now - free_since )) -ge "$SETTLE_S" ] && break
  else
    [ -n "$free_since" ] && log "lock taken again: $st"
    free_since=""
    [ $(( now - last )) -ge 600 ] && { log "waiting: $st"; last=$now; }
  fi
  sleep 30
done
log "starting overnight_1129 with SKIP_FETCH=1 -> $OUT"
SKIP_FETCH=1 SUMMARY_MD=${SUMMARY_MD:-docs/results/overnight_1129_bc.md} \
  COMMIT_TITLE="${COMMIT_TITLE:-Overnight 2026-11-29 re-run of b) VLN dev run + c) VLM eval (after the rc=126 fix, INC-20261129-07): results + summary}" \
  scripts/overnight_1129.sh --out "$OUT"
rc=$?; log "overnight_1129 (b + c) rc=$rc"; exit $rc
}
main "$@"; exit $?
