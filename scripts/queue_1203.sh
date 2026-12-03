#!/usr/bin/env bash
# Queue of 2026-12-03 (user: "queue the VLA laptop inference check under the GPU lock behind today's Gurdy 4.0 queue"):
#   1) VLN fixes 13-14 offline model check (CPU Ollama on :11437, nice 19, 4 threads) UNDER the lock (so no Gazebo measurement of
#      anyone runs next to it): DEV 46 alone / + fallback, regression v1 / v2 / v3; base = blind v2 config + fixes 7-11, vs + 13-14;
#      runs first because the VLA image was still downloading when the lock came free (2026-12-03 04:45 UTC); lock released after
#   2) wait until the VLA image + weights are ready (scripts/vla_infer_check.sh prepare done; max 4 h), then
#      scripts/vla_infer_check.sh run      (yields to other projects' waiting jobs, quiet gate, holds the lock for the whole check)
#   nohup scripts/queue_1203.sh > docs/results/data/queue_1203/queue.out 2>&1 &
# Only PIDs this script starts are stopped (the CPU Ollama it starts). Body in main() (INC-20261129-12). Do not edit while it runs.
main() {
set -uo pipefail
cd "$(dirname "$0")/.."
local D=docs/results/data/queue_1203; mkdir -p "$D"
log() { echo "$(date -u '+%F %T') UTC $*" | tee -a "$D/queue.log"; }
log "queue_1203 start, commit $(git rev-parse --short HEAD)"
log "1) VLN fixes 13-14 offline (CPU Ollama)"
source scripts/lib_wait_quiet.sh; source scripts/lib_yield.sh
yield_wait log; wait_quiet log
source scripts/gpu_lock.sh && gpu_lock_acquire "gurdy3:vln_fix1314_offline" || { log "no lock"; return 1; }
local O=docs/results/data/vln_fix1314; mkdir -p "$O/logs"
OLLAMA_HOST=127.0.0.1:11437 OLLAMA_LLM_LIBRARY=cpu CUDA_VISIBLE_DEVICES=-1 OLLAMA_MODELS=$HOME/ollama_models \
  nice -n 19 "$HOME/ollama/bin/ollama" serve > "$O/ollama_cpu.log" 2>&1 &
local OPID=$!
sleep 8
export OLLAMA_URL=http://127.0.0.1:11437 GURDY_OLLAMA_NUM_THREAD=4 GURDY_OLLAMA_TIMEOUT_S=120 PYTHONPATH=gurdy_core
local PY=$HOME/projects/.venv-gurdy3/bin/python
local BASE=(--fix stop_goal --fix vocab_phrases --fix via_first --fix strict_handoff --fix avoid_by_code
            --fix goal_role --fix room_hysteresis --fix nav_lexicon --fix passing_after_goal --fix quiet_repair)
echo "commit $(git rev-parse --short HEAD) start $(date -u +%T)" > "$O/run.log"
nice -n 19 $PY -m brain.vln.preflight --model gurdy-sft-400 >> "$O/run.log" 2>&1 || nice -n 19 $PY -m brain.vln.preflight --model gurdy-sft-400 >> "$O/run.log" 2>&1
local cfg X s
for cfg in base fix1314; do
  X=("${BASE[@]}"); [ $cfg = fix1314 ] && X+=(--fix nav_lexicon_v3 --fix avoid_quantifier)
  nice -n 19 $PY -m brain.eval.vln_dev --model gurdy-sft-400 --no-fallback --repair-final-pass "${X[@]}" --out "$O/dev46_alone_$cfg.json" > "$O/logs/dev46_alone_$cfg.log" 2>&1; echo "dev46_alone_$cfg rc=$? $(date -u +%T)" >> "$O/run.log"
  nice -n 19 $PY -m brain.eval.vln_dev --model gurdy-sft-400 --repair-final-pass "${X[@]}" --out "$O/dev46_fallback_$cfg.json" > "$O/logs/dev46_fallback_$cfg.log" 2>&1; echo "dev46_fallback_$cfg rc=$? $(date -u +%T)" >> "$O/run.log"
  for s in vln_regression_v1 vln_regression_v2 vln_regression_v3; do
    nice -n 19 $PY -m brain.eval.vln_offline_suite brain/eval/$s.yaml --model gurdy-sft-400 --repair-final-pass --codes-from-verdicts "${X[@]}" --out "$O/${s}_$cfg.json" > "$O/logs/${s}_$cfg.log" 2>&1; echo "${s}_$cfg rc=$? $(date -u +%T)" >> "$O/run.log"
  done
done
echo DONE >> "$O/run.log"
ps -o pid,args -p "$OPID" | grep -q 'ollama serve' && kill "$OPID"; wait "$OPID" 2>/dev/null
gpu_lock_release
log "VLN offline done"
local t0; t0=$(date +%s)
until docker image inspect gurdy3/vla:cuda >/dev/null 2>&1 && [ -d "$HOME/hf_cache/hub/models--lerobot--smolvla_base" ] && [ -f /tmp/vla_prep/cpu_dry.json ]; do
  [ $(( $(date +%s) - t0 )) -lt 14400 ] || { log "VLA image / weights not ready after 4 h: skipping the VLA check"; break; }
  sleep 60
done
if [ -f /tmp/vla_prep/cpu_dry.json ]; then
  log "2) VLA inference check"
  scripts/vla_infer_check.sh run >> "$D/vla_infer_check.out" 2>&1; log "vla_infer_check rc=$?"
  tail -1 "$(ls -d docs/results/data/vla_infer_check/*/ 2>/dev/null | tail -1)run.log" 2>/dev/null | tee -a "$D/queue.log"
fi
log "queue_1203 done"
}
[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }
