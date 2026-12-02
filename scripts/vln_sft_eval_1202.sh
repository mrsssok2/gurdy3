#!/usr/bin/env bash
# gurdy-vln-v1 vs gurdy-sft-400 on a CPU-only Ollama (user, 2026-12-02). No GPU, no lock (the humanoid has the lock today).
#   1. the planned eval (= scripts/vln_sft_vast.sh eval, same commands): DEV 46 alone + with fallback, DEV episodes, regression v1 / v2
#   2. blind v3 OFFLINE (brain/eval/vln_blind_offline.py, 5 configs): full records in brain/runs/vln_blind_offline/ (user only),
#      brief.txt = totals + codes (the only file the assistant reads)
#   3. the old agent command sets v1 / v1_1 / ood_v1 with each model as the AGENT model (forgetting check)
# CPU sharing (user): nice 19, at most 4 Ollama threads (GURDY_OLLAMA_NUM_THREAD=4 -> options.num_thread on every request), and no
# step STARTS when it could still run into 14:40-16:00 IST (each step has its own margin; it waits until 16:00 instead).
#   nohup scripts/vln_sft_eval_1202.sh > /tmp/vln_sft_eval_1202.out 2>&1 &
#   STEPS="dev blind agent" (default all), MODELS (default "gurdy-sft-400 gurdy-vln-v1"), DRY_RUN=1 (print the steps only)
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

main() {
  cd "$(dirname "$0")/.." || return 1
  NAME=vln_sft_v1; MODEL_NAME=gurdy-vln-v1
  OUTD=docs/results/data/$NAME; mkdir -p "$OUTD/logs"
  local P=${EVAL_PORT:-11437} OB=${OLLAMA_BIN:-$HOME/ollama/bin/ollama} G=models/llm/$MODEL_NAME-q4km.gguf
  local PY=${PY:-$HOME/projects/.venv-gurdy3/bin/python} STEPS=${STEPS:-"dev blind agent"} MODELS=${MODELS:-"gurdy-sft-400 $MODEL_NAME"}
  [ -f "$G" ] || { echo "missing $G (unpack first)"; return 1; }
  export OLLAMA_HOST=127.0.0.1:$P OLLAMA_URL=http://127.0.0.1:$P GURDY_OLLAMA_NUM_THREAD=4 OLLAMA_NUM_THREAD=4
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
    LOGDIR=brain/runs/vln_blind_offline step 45 blind_v3_offline -- "$PY" -m brain.eval.vln_blind_offline brain/eval/blind/vln_blind_v3.yaml --run-dir "$BR" \
      --config sft400_alone --config sft400_fallback --config blindv2_config --config vlnv1_alone --config vlnv1_fallback
    log "blind brief: $BR/brief.txt (the run's own log stays in brain/runs, gitignored: it may hold tracebacks with case text)"
  fi
  if [[ " $STEPS " == *" agent "* ]]; then
    for m in $MODELS; do
      for s in v1 v1_1 ood_v1; do
        step 60 "agent_${s}_$m" -- "$PY" -m brain.eval.run --agent $m --set $s --json "$OUTD/agent_${s}_$m.json"
      done
    done
  fi
  if [ -n "$OPID" ] && ps -o pid=,args= -p "$OPID" | grep -q "ollama serve"; then kill "$OPID"; log "stopped CPU Ollama pid $OPID"; fi
  log "DONE"
}
main "$@"; exit $?
