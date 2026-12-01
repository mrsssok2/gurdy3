#!/usr/bin/env bash
# Queue: unpack the Vast det_v33_s results (2026-12-01) AFTER another job (AFTER_PID, e.g. Gurdy 4.0's red-team v2 waiting for the lock),
# then scripts/p9b_v33_vast.sh unpack = laptop eval (p9b_v33_night.sh eval: ONNX inference only, its own quiet gate + GPU lock) -> report ->
# decide (decision only; the runtime detector is NOT switched without APPLY=1). Body in main() (INC-20261129-12).
#   AFTER_PID=<pid> nohup scripts/queue_p9b_v33_unpack.sh TAR SHA256 > /tmp/queue_p9b_v33_unpack.out 2>&1 &
main() {
  set -uo pipefail
  cd "$(dirname "$0")/.."
  local T=${1:?usage: TAR SHA256} SHA=${2:?usage: TAR SHA256}
  log() { echo "$(date -u +%T) $*"; }
  if [ -n "${AFTER_PID:-}" ]; then
    log "waiting for pid $AFTER_PID to exit ($(ps -o args= -p "$AFTER_PID" 2>/dev/null))"
    while kill -0 "$AFTER_PID" 2>/dev/null; do sleep 30; done
    log "pid $AFTER_PID exited"
  fi
  env -u APPLY scripts/p9b_v33_vast.sh unpack "$T" "$SHA"; local rc=$?          # never --apply (INC-20261201-12)
  log "unpack rc=$rc"; return $rc
}
main "$@"; exit $?
