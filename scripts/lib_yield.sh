# Yield to another project's waiting job (2026-12-01, INC-20261201-13: Gurdy 4.0's red-team v2 needs a 600 s quiet window and lost the
# GPU lock to our 300 s queues every time). Source it, then call `yield_wait LOGFN` before every wait_quiet.
#   YIELD_PID   pid of the job we let go first (empty = no gate)
#   YIELD_LOG / YIELD_LINE   optional: a line in that job's log that means "done" (fixed string)
# Returns when YIELD_PID is gone OR YIELD_LINE is in YIELD_LOG. Never signals anything.
yield_done() {
  [ -z "${YIELD_PID:-}" ] && return 0
  kill -0 "$YIELD_PID" 2>/dev/null || return 0
  case "$(ps -o stat= -p "$YIELD_PID" 2>/dev/null)" in Z*|"") return 0 ;; esac          # exited, not yet reaped
  [ -n "${YIELD_LOG:-}" ] && [ -n "${YIELD_LINE:-}" ] && grep -qF -- "$YIELD_LINE" "$YIELD_LOG" 2>/dev/null && return 0
  return 1
}
yield_wait() {
  local logf=${1:-echo} said=0
  while ! yield_done; do
    [ $said = 0 ] && { $logf "yield: waiting for pid $YIELD_PID ($(ps -o args= -p "$YIELD_PID" 2>/dev/null)) to finish${YIELD_LINE:+ or '$YIELD_LINE' in $YIELD_LOG}"; said=1; }
    sleep "${YIELD_POLL_S:-30}"
  done
  [ $said = 1 ] && $logf "yield: done, going on"
  return 0
}
