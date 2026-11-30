# Source me (cwd = repo root). wait_quiet: block until a Gazebo run may START on this shared machine (2026-11-30, user rule):
#   the shared GPU lock is free AND the 1-min load average has stayed < LOAD_MAX (8) for QUIET_S (300 s) in a row.
# Why: other projects' CPU jobs (no GPU lock: gurdy4 pytest, humanoid RL diagnostics) slowed the sim to 0.19 x real time on
# 2026-11-30 (load1 ~32 on 12 CPUs; mini_cone_3 retest, INC-20261130-01). Logs "waiting: ..." every LOG_EVERY_S (300 s).
#   LOAD_MAX (8)  QUIET_S (300)  POLL_S (15)  LOADAVG_FILE (/proc/loadavg; tests)  GPU_LOCK (scripts/gpu_lock.sh)
# The caller's script takes the lock itself right after (a few seconds' race: gpu_lock_acquire then simply waits).
wait_quiet() {   # wait_quiet LOG_FUNCTION
  local logf=${1:-echo} max=${LOAD_MAX:-8} quiet=${QUIET_S:-300} poll=${POLL_S:-15} every=${LOG_EVERY_S:-300}
  local since="" last=0 now st l1 why
  while :; do
    now=$(date +%s); st=$(scripts/gpu_lock.sh status); l1=$(cut -d' ' -f1 "${LOADAVG_FILE:-/proc/loadavg}")
    if [ "$st" = free ] && awk -v l="$l1" -v m="$max" 'BEGIN { exit !(l < m) }'; then
      [ -n "$since" ] || { since=$now; "$logf" "quiet: lock free, load1 $l1 < $max; holding for ${quiet} s"; }
      if [ $(( now - since )) -ge "$quiet" ]; then "$logf" "quiet for ${quiet} s (lock free, load1 $l1): starting"; return 0; fi
    else
      since=""
      if [ "$st" != free ]; then why="GPU lock $st"; else why="load1 $l1 >= $max"; fi
      [ $(( now - last )) -ge "$every" ] && { "$logf" "waiting: $why"; last=$now; }
    fi
    sleep "$poll"
  done; }
