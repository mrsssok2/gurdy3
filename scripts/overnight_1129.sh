#!/usr/bin/env bash
# Overnight run 2026-11-29 (written that day; NOT run yet; the user launches it ~22:30 IST = 17:00 UTC). NO training of any kind.
#
#   nohup scripts/overnight_1129.sh > /tmp/overnight_1129.out 2>&1 &         full run, commit + push at the end
#   VLM_PULL=1 nohup scripts/overnight_1129.sh ...                            also download the VLM models (moondream ~1.7 GB,
#                                                                             qwen2.5vl:3b ~3 GB) if missing -- network, can be slow
#   DRY_RUN=1 scripts/overnight_1129.sh --out DIR                             CPU test of the control flow (stubs; no lock, no Docker)
#
# ONE batch under the shared GPU lock (scripts/gpu_lock.sh), one block after the other, scripts/sys_monitor.py for the whole night:
#   a) FETCH retest with today's fixes (server gate, ttl 60 s, colour match >= 2 votes, re-approach split at 0.10 m sideways,
#      GT pose track ON): mini_toolbox_1/2/3 + mini_cone_1/2/3 of the overnight_1127 plan, via scripts/overnight_1128.sh
#      (ONLY=..., SKIP_CONE=1, its own 3-failed-starts-in-a-row rule, its deadline = what is left of ours)
#      -> do toolboxes still fall (GT track), do the cones match
#   b) VLN: the first Gazebo dev run (scripts/vln_dev_run.sh = 3 DEV episodes, keyword planner, graded from GT; never report them as
#      held-out) with RUN_DIR inside this run's output
#   c) VLM GPU eval (scripts/vlm_eval.sh: moondream + qwen2.5vl:3b on 60 rendered frames); every Ollama model unloaded at the end
#      (checked with /api/ps); missing models are skipped unless VLM_PULL=1
# Rules: a block that fails to START (non-zero exit before producing results: preflight / build / Ollama) is retried, and skipped
# after 3 failed starts in a row; a block is not started when its WORST case does not fit before the deadline (DEADLINE_H, 10 h from
# THIS start) and every block runs with a wall budget (timeout -> its own clean-up, then `docker rm -f` of its known container);
# at the end: summary docs/results/overnight_1129.md, logs redacted, commit + push (NO_COMMIT=1: leave on disk).
# Env: DEADLINE_H (10), SKIP_FETCH / SKIP_VLN / SKIP_VLM (=1), VLM_PULL (0), VLM_N (60), FETCH_IDS (the 6 above).
# Body in main() (INC-20261129-12): bash reads a script by byte offset while it runs, so an edit to this file during a run made
# the running copy execute garbage; a function body is parsed completely before it starts. Do not edit while it runs anyway.
main() {
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=""
while [ $# -gt 0 ]; do case "$1" in --out) OUT=$2; shift ;; *) echo "unknown argument $1 (--out DIR)"; exit 2 ;; esac; shift; done
OUT=${OUT:-docs/results/data/overnight_1129}
SUMMARY_MD=${SUMMARY_MD:-docs/results/overnight_1129.md}; [ "${DRY_RUN:-0}" = 1 ] && SUMMARY_MD=$OUT/summary.md
# Every script a block EXECUTES (not sources) must be executable: overnight_1129 lost b) + c) to rc=126 (INC-20261129-07: core.filemode
# false + index mode 100644 -> the merge checked them out 644; the DRY stubs never exec them). Checked in DRY_RUN too, before the lock.
EXEC_CALLEES=(scripts/overnight_1128.sh scripts/vln_dev_run.sh scripts/vln_eval.sh scripts/vlm_eval.sh)
for f in "${EXEC_CALLEES[@]}"; do
  [ -x "$f" ] || { echo "PREFLIGHT: $f is not executable (chmod +x; git update-index --chmod=+x): not starting"; exit 126; }
done
if [ "${DRY_RUN:-0}" != 1 ]; then
  source scripts/gpu_lock.sh && gpu_lock_acquire "gurdy3:$(basename "$0")" || exit 1
fi
mkdir -p "$OUT"
LOG=$OUT/run.log; EVENTS=$OUT/events.jsonl
START_S=$(date +%s); STAMP=$(date -u +%Y%m%d_%H%M%S)
DEADLINE_S=$(python3 -c "print(int(float('${DEADLINE_H:-10}') * 3600))")
FETCH_IDS=${FETCH_IDS:-"mini_toolbox_1 mini_toolbox_2 mini_toolbox_3 mini_cone_1 mini_cone_2 mini_cone_3"}
# Time per block (min): TYPICAL from today's measured runs, WORST = the hard budget the block runs under (see docs/results/overnight_1129_plan.md).
#  a) per fetch try: stack start + stop ~2.5 min + the try (toolbox 225-1388 s, cone 488-1222 s measured today; 1800 s limit)
A_TYP=100; A_WORST=200          # 6 tries x (~14 + 2.5) min | 6 x (30 + 3) min
B_TYP=60;  B_WORST=150          # 3 episodes (limits 1200/1200/300 s sim at ~0.4 x real time, + stack starts) | budget
C_TYP=20;  C_WORST=90           # 2 models x 60 frames + model loads (NOT measured; + the download if VLM_PULL=1) | budget
END_S=600                       # summary + commit + push reserve
log() { echo "$(date -u +%T) $*" | tee -a "$LOG"; }
event() { python3 -c 'import json,sys,time; d=dict(a.split("=",1) for a in sys.argv[2:]); d={"t": time.strftime("%H:%M:%S", time.gmtime()), "type": sys.argv[1], **d}; print(json.dumps(d))' "$@" >> "$EVENTS"; }
left() { echo $(( DEADLINE_S - $(elapsed) - END_S )); }

MON_PID=""
finish() {
  [ -n "${FINISHED:-}" ] && return; FINISHED=1
  [ -n "$MON_PID" ] && kill -TERM "$MON_PID" 2>/dev/null && log "monitor (pid $MON_PID) stopped"
  python3 scripts/overnight_1129_report.py "$OUT" --out "$SUMMARY_MD" > /dev/null 2>>"$LOG" && log "summary: $SUMMARY_MD"
  log "end after $(( $(elapsed) / 60 )) min; docker ps: $(docker_count) containers"
  if [ "${DRY_RUN:-0}" != 1 ] && [ "${NO_COMMIT:-0}" != 1 ]; then
    python3 scripts/redact_logs.py inplace "$OUT" >/dev/null 2>&1
    local extra=(); for f in "$SUMMARY_MD" docs/results/overnight_1129_fetch.md; do [ -e "$f" ] && extra+=("$f"); done
    git add -- "$OUT" "${extra[@]}" && git commit -q -m "${COMMIT_TITLE:-Overnight 2026-11-29: fetch retest (toolboxes / cones, GT pose track) + first VLN Gazebo dev run + VLM GPU eval (results + summary)}

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- "$OUT" "${extra[@]}" && git pull --no-rebase -q && git push -q \
      && log "committed + pushed" || log "WARNING: commit / push failed (results are on disk)"
  fi; }
trap 'log "interrupted"; finish; exit 130' INT TERM
trap finish EXIT

# ---------------------------------------------------------------- block runners (DRY_RUN replaces them: scripts/lib_overnight_1129_dryrun.sh)
if [ "${DRY_RUN:-0}" = 1 ]; then source scripts/lib_overnight_1129_dryrun.sh; fi
declare -F elapsed >/dev/null || elapsed() { echo $(( $(date +%s) - START_S )); }
declare -F docker_count >/dev/null || docker_count() { docker ps -q | wc -l; }
declare -F run_fetch >/dev/null || run_fetch() {   # run_fetch BUDGET_S -> exit code of overnight_1128.sh
  ONLY="$FETCH_IDS" SKIP_CONE=1 NO_COMMIT=1 SYSMON=0 GT_TRACK=1 SUMMARY_MD=docs/results/overnight_1129_fetch.md \
    DEADLINE_H=$(python3 -c "print($1 / 3600)") timeout -k 120 --signal=INT "$1" scripts/overnight_1128.sh --out "$OUT/fetch" \
    > "$OUT/logs/fetch.out" 2>&1; }
declare -F run_vln >/dev/null || run_vln() {       # run_vln BUDGET_S -> exit code of vln_dev_run.sh
  local rc; RUN_DIR="$OUT/vln" MODEL=keyword WALL_FACTOR=3 timeout -k 120 --signal=TERM "$1" scripts/vln_dev_run.sh > "$OUT/logs/vln.out" 2>&1
  rc=$?; docker rm -f gurdy3_vln_eval >/dev/null 2>&1; return $rc; }
declare -F run_vlm >/dev/null || run_vlm() {       # run_vlm BUDGET_S -> exit code of vlm_eval.sh
  local rc; OUT="$OUT/vlm" N="${VLM_N:-60}" PULL="${VLM_PULL:-0}" timeout -k 60 --signal=TERM "$1" scripts/vlm_eval.sh > "$OUT/logs/vlm.out" 2>&1
  rc=$?; return $rc; }
declare -F ollama_unload_all >/dev/null || ollama_unload_all() {   # -> prints the models still loaded afterwards ("" = none)
  . scripts/lib_ollama.sh 2>/dev/null
  local api="localhost:${OLLAMA_PORT:-11435}" m
  curl -s -m 5 "$api/api/version" >/dev/null 2>&1 || { echo ""; return 0; }          # Ollama not running: nothing loaded
  for m in $(curl -s -m 5 "$api/api/ps" | python3 -c 'import json,sys; print(" ".join(x["name"] for x in json.load(sys.stdin).get("models", [])))' 2>/dev/null); do
    curl -s -m 30 "$api/api/generate" -d "{\"model\":\"$m\",\"keep_alive\":0}" >/dev/null; done
  sleep 3; curl -s -m 5 "$api/api/ps" | python3 -c 'import json,sys; print(" ".join(x["name"] for x in json.load(sys.stdin).get("models", [])))' 2>/dev/null; }
declare -F block_produced >/dev/null || block_produced() {   # block_produced NAME -> 0 if the block left results (= it started)
  case "$1" in
    fetch) [ -s "$OUT/fetch/fetch/tries.jsonl" ] ;;
    vln) ls "$OUT"/vln/episodes/*.json >/dev/null 2>&1 ;;
    vlm) ls "$OUT"/vlm/*/summary.json "$OUT"/vlm/summary.json >/dev/null 2>&1 ;;
  esac; }

# block NAME TYP_MIN WORST_MIN RUNNER: retried on a failed START, skipped after 3 in a row, never started past the deadline
block() {
  local name=$1 typ=$2 worst=$3 runner=$4 n=0 rc t0 budget
  event block_start block="$name"
  while :; do
    if [ "$(left)" -lt $(( worst * 60 )) ]; then
      budget=$(left)
      if [ "$budget" -lt $(( typ * 60 )) ]; then
        event block_skip block="$name" reason=deadline; log "$name: skipped, does not fit before the deadline (left $((budget / 60)) min, typical $typ)"; return 0
      fi
      log "$name: only $((budget / 60)) min left (worst case $worst): running with that budget"
    else
      budget=$(( worst * 60 ))
    fi
    t0=$(date +%s); log "$name: start (budget $((budget / 60)) min, typical $typ min)"
    "$runner" "$budget"; rc=$?
    log "$name: rc=$rc after $(( ($(date +%s) - t0) / 60 )) min; docker ps $(docker_count)"
    event block_end block="$name" rc="$rc" wall_s="$(( $(date +%s) - t0 ))" attempt="$((n + 1))"
    if [ "$(docker_count)" != 0 ]; then log "WARNING: $name left containers running"; fi
    if [ "$rc" = 0 ] || block_produced "$name"; then return 0; fi
    n=$((n + 1)); event start_fail block="$name" n="$n"
    if [ "$n" -ge 3 ]; then event block_skip block="$name" reason="3 failed starts"; log "$name: skipped after 3 failed starts in a row"; return 0; fi
    log "$name: failed to start ($n/3), retrying in ${RETRY_S:-60} s"; sleep "${RETRY_S:-60}"
  done
}

# ---------------------------------------------------------------- preflight
if [ "$(docker_count)" != 0 ]; then echo "docker ps not empty: not starting (one heavy workload at a time)"; trap - EXIT; exit 1; fi
mkdir -p "$OUT/logs"
log "overnight_1129 start (dry=${DRY_RUN:-0}, deadline ${DEADLINE_H:-10} h, out $OUT); NO training in this run"
log "estimate: a) fetch x6 ~${A_TYP} min (worst ${A_WORST}), b) VLN dev x3 ~${B_TYP} (worst ${B_WORST}), c) VLM eval ~${C_TYP} (worst ${C_WORST}, + download if VLM_PULL=1); total ~$(( (A_TYP + B_TYP + C_TYP) / 60 )).$(( (A_TYP + B_TYP + C_TYP) % 60 * 10 / 60 )) h"
event run_start
if [ "${DRY_RUN:-0}" != 1 ] && [ "${SYSMON:-1}" = 1 ]; then
  python3 scripts/sys_monitor.py "$OUT/monitor/sysmon_$STAMP.jsonl" --interval 10 >/dev/null 2>&1 &
  MON_PID=$!; log "monitor: pid $MON_PID -> $OUT/monitor/sysmon_$STAMP.jsonl (10 s)"
fi
[ "${SKIP_FETCH:-0}" = 1 ] || block fetch "$A_TYP" "$A_WORST" run_fetch
[ "${SKIP_VLN:-0}" = 1 ] || block vln "$B_TYP" "$B_WORST" run_vln
[ "${SKIP_VLM:-0}" = 1 ] || block vlm "$C_TYP" "$C_WORST" run_vlm
still=$(ollama_unload_all)
event ollama_unloaded still_loaded="$still"
log "Ollama: models still loaded after the unload: ${still:-none}"
log "all blocks done"
}
main "$@"; exit $?
