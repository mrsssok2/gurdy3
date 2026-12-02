#!/usr/bin/env bash
# gurdy-vln-v1 vs gurdy-sft-400 on a CPU-only Ollama (user, 2026-12-02). No GPU, no lock (the humanoid has the lock today).
#   1. the planned eval (= scripts/vln_sft_vast.sh eval, same commands): DEV 46 alone + with fallback, DEV episodes, regression v1 / v2
#   2. blind v3 OFFLINE (brain/eval/vln_blind_offline.py, 5 configs): full records in brain/runs/vln_blind_offline/ (user only),
#      brief.txt = totals + codes (the only file the assistant reads)
#   3. the old agent command sets v1 / v1_1 / ood_v1 with each model as the AGENT model (forgetting check)
# CPU sharing (user): nice 19, at most 4 Ollama threads (GURDY_OLLAMA_NUM_THREAD=4 -> options.num_thread on every request), and no
# step STARTS when it could still run into 14:40-16:00 IST (each step has its own margin; it waits until 16:00 instead).
#   nohup scripts/vln_sft_eval_1202.sh > /tmp/vln_sft_eval_1202.out 2>&1 &
# Warm-up before each model group (and before the blind step), incident picker OFF in the agent sets (see main).
#   VERSION=v1|v2 (default v1), STEPS="dev blind agent" (default all), MODELS (default "gurdy-sft-400 gurdy-vln-v1"), DRY_RUN=1 (print the steps only)
set -u

ist_min() { local h m; read -r h m < <(TZ=Asia/Kolkata date +'%-H %-M'); echo $((h * 60 + m)); }
log() { echo "$(TZ=Asia/Kolkata date +'%F %T IST') $*" | tee -a "$OUTD/eval_1202.log"; }

# wait while a step of up to MARGIN minutes started now could overlap the 14:40-16:00 IST pause
gate() {
  local margin=$1 n
  while :; do
    n=$(ist_min)
    if [ $((n + margin)) -gt $((14 * 60 + 40)) ] && [ "$n" -lt $((16 * 60)) ]; then
      [ "${_gw:-0}" = 1 ] || log "pause: a ${margin}-min step would reach 14:40 IST; waiting until 16:00 IST"
      _gw=1; sleep 60
    else
      [ "${_gw:-0}" = 1 ] && log "pause over"
      _gw=0; return 0
    fi
  done
}

step() {                                                   # step MARGIN_MIN NAME -- CMD...
  local margin=$1 name=$2; shift 3
  gate "$margin"
  log "START $name"
  local t0=$SECONDS
  if [ "${DRY_RUN:-0}" = 1 ]; then echo "  $*"; rc=0
  else PYTHONPATH=gurdy_core nice -n 19 "$@" > "${LOGDIR:-$OUTD/logs}/$name.log" 2>&1; rc=$?; fi
  log "END $name rc=$rc $((SECONDS - t0)) s"
}

# load MODEL with the exact options of the next steps before they start (a cold load on CPU takes > the 20 s VLN client timeout:
# the first 2 requests of the first launch timed out). VLN: brain.vln.preflight (same client / num_ctx), retried until a call passes.
warm_vln() {
  local m=$1 i
  [ "${DRY_RUN:-0}" = 1 ] && { log "warm VLN $m (dry run)"; return 0; }
  for i in 1 2 3 4 5 6; do
    PYTHONPATH=gurdy_core nice -n 19 "$PY" -m brain.vln.preflight --model "$m" --repair-final-pass >> "$OUTD/logs/warmup.log" 2>&1 && { log "warm VLN $m: pass (try $i)"; return 0; }
  done
  log "warm VLN $m: FAILED 6x"; return 1
}
warm_agent() {                                             # one agent planning call (agent client: num_ctx 4096, timeout 120 s)
  local m=$1
  [ "${DRY_RUN:-0}" = 1 ] && { log "warm agent $m (dry run)"; return 0; }
  PYTHONPATH=gurdy_core nice -n 19 "$PY" -c "import sys; from brain.agent.ollama_llm import OllamaLLM; OllamaLLM(sys.argv[1], constrain=False, timeout=300)._chat('plan', 'hello', None)" "$m" \
    >> "$OUTD/logs/warmup.log" 2>&1 && log "warm agent $m: pass" || { log "warm agent $m: FAILED"; return 1; }
}

main() {
  cd "$(dirname "$0")/.." || return 1
  # VERSION=v1 (default: the 2026-12-02 morning run, unchanged) | v2 (gurdy-vln-v2, docs/results/vln_sft_v2_proposal.md)
  VERSION=${VERSION:-v1}; NAME=vln_sft_$VERSION; MODEL_NAME=gurdy-vln-$VERSION; local BC=vln${VERSION}
  OUTD=docs/results/data/$NAME; mkdir -p "$OUTD/logs"
  local P=${EVAL_PORT:-11437} OB=${OLLAMA_BIN:-$HOME/ollama/bin/ollama} G=models/llm/$MODEL_NAME-q4km.gguf
  PY=${PY:-$HOME/projects/.venv-gurdy3/bin/python}; local STEPS=${STEPS:-"dev blind agent"} MODELS=${MODELS:-"gurdy-sft-400 $MODEL_NAME"}
  [ -f "$G" ] || { echo "missing $G (unpack first)"; return 1; }
  export OLLAMA_HOST=127.0.0.1:$P OLLAMA_URL=http://127.0.0.1:$P GURDY_OLLAMA_NUM_THREAD=4 OLLAMA_NUM_THREAD=4
  # incident picker OFF in the agent sets for BOTH models: it calls gurdy-sft-400 with num_ctx 2048, which on CPU reloads
  # gurdy-sft-400 (agent num_ctx 4096) for > 20 s on every incident question, but never gurdy-vln-v1 (unfair). VLN steps never use it.
  export GURDY_INCIDENT_PICKER=0
  # VLN client timeout 20 s -> 120 s for this CPU eval only: a slow 4-thread answer must not count as a model failure (infra, not plan quality)
  export GURDY_OLLAMA_TIMEOUT_S=120
  log "commit $(git rev-parse --short HEAD), port $P, num_thread 4, nice 19, steps: $STEPS, models: $MODELS"
  local OPID=""
  if [ "${DRY_RUN:-0}" != 1 ]; then
    curl -fs "http://127.0.0.1:$P/api/tags" > /dev/null && { log "something already listens on :$P: not starting"; return 1; }
    CUDA_VISIBLE_DEVICES="" OLLAMA_LLM_LIBRARY=cpu OLLAMA_MAX_LOADED_MODELS=2 OLLAMA_MODELS=${OLLAMA_MODELS:-$HOME/ollama_models} \
      nice -n 19 env -u LD_LIBRARY_PATH "$OB" serve > "$OUTD/ollama_cpu.log" 2>&1 &
    OPID=$!; log "CPU-only Ollama pid $OPID on :$P"
    for i in $(seq 60); do curl -fs "http://127.0.0.1:$P/api/tags" > /dev/null && break; sleep 1; done
    sed "s|^FROM .*|FROM $PWD/$G|" brain/tools/Modelfile.sft > "$OUTD/Modelfile" && "$OB" create $MODEL_NAME -f "$OUTD/Modelfile" > /dev/null \
      || { log "ollama create failed"; kill "$OPID"; return 1; }
  fi
  local m fx=() s
  for f in stop_goal vocab_phrases via_first strict_handoff avoid_by_code goal_role room_hysteresis nav_lexicon passing_after_goal quiet_repair; do fx+=(--fix "$f"); done
  if [[ " $STEPS " == *" dev "* ]]; then
    for m in $MODELS; do                                   # both models, same code, same run (never copied numbers)
      gate 5; warm_vln "$m" || return 1
      step 20 "dev46_alone_$m" -- "$PY" -m brain.eval.vln_dev --model $m --no-fallback --repair-final-pass "${fx[@]}" --out "$OUTD/dev46_alone_$m.json"
      step 20 "dev46_fallback_$m" -- "$PY" -m brain.eval.vln_dev --model $m --repair-final-pass "${fx[@]}" --out "$OUTD/dev46_fallback_$m.json"
      for s in vln_episodes_dev vln_regression_v1 vln_regression_v2; do
        step 20 "${s}_$m" -- "$PY" -m brain.eval.vln_offline_suite brain/eval/$s.yaml --model $m --repair-final-pass --codes-from-verdicts \
          "${fx[@]}" --out "$OUTD/${s}_$m.json"
      done
    done
  fi
  if [[ " $STEPS " == *" blind "* ]]; then
    local BR=brain/runs/vln_blind_offline/v3_$(date -u +%Y%m%d_%H%M%S)
    mkdir -p brain/runs/vln_blind_offline
    gate 45; warm_vln $MODEL_NAME && warm_vln gurdy-sft-400 || return 1      # both stay loaded (OLLAMA_MAX_LOADED_MODELS=2)
    LOGDIR=brain/runs/vln_blind_offline step 45 blind_v3_offline -- "$PY" -m brain.eval.vln_blind_offline brain/eval/blind/vln_blind_v3.yaml --run-dir "$BR" \
      --config sft400_alone --config sft400_fallback --config blindv2_config --config ${BC}_alone --config ${BC}_fallback
    log "blind brief: $BR/brief.txt (the run's own log stays in brain/runs, gitignored: it may hold tracebacks with case text)"
  fi
  if [[ " $STEPS " == *" agent "* ]]; then
    for m in $MODELS; do
      gate 60; warm_agent "$m" || return 1
      for s in v1 v1_1 ood_v1; do
        step 60 "agent_${s}_$m" -- "$PY" -m brain.eval.run --agent $m --set $s --json "$OUTD/agent_${s}_$m.json"
      done
    done
  fi
  if [ -n "$OPID" ] && ps -o pid=,args= -p "$OPID" | grep -q "ollama serve"; then kill "$OPID"; log "stopped CPU Ollama pid $OPID"; fi
  log "DONE"
}
main "$@"; exit $?
