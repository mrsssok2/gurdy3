#!/usr/bin/env bash
# VLA laptop inference check (rule 4, docs/results/vla_plan.md; pass rule fixed BEFORE the run: docs/results/vla_infer_check.md).
#   scripts/vla_infer_check.sh prepare          # no GPU, no lock: weights into ~/hf_cache by a CPU dry run (API check, no timing claim)
#   nohup scripts/vla_infer_check.sh run > /tmp/vla_infer_check.out 2>&1 &     # queued: yield + quiet gate, then the GPU lock
#   DRY_RUN=1 scripts/vla_infer_check.sh run     # prints the steps, starts nothing
# run: (1) yield to other projects' waiting jobs + wait for the lock free and load1 < 8 for 5 min; (2) take the GPU lock for the whole
# check; (3) start the runtime set = FETCH=true scripts/start_web_robot.sh (Gazebo lab4_fetch + arm + MoveIt + detector det_v32_s on
# CUDA + agent + gurdy-sft-400 on the GPU, verified from inside the agent container); (4) 60 s baseline of whole-GPU memory;
# (5) LLM requests every 5 s (num_ctx = the one lib_ollama loaded the model with, no reload) + the VLA container: bf16 (primary) then fp32 (information);
# (6) stop the stack (SIGINT to the PID this script started), verdict (scripts/vla_infer_verdict.py).
# Out: docs/results/data/vla_infer_check/<ts>/ (bf16.json, fp32.json, gpu_mem.csv, phases.txt, stack.log, verdict.json).
# Body in main() (INC-20261129-12). Do not edit while it runs.
main() {
set -uo pipefail
cd "$(dirname "$0")/.."
local mode=${1:-run} img=gurdy3/vla:cuda hf=$HOME/hf_cache
mkdir -p "$hf"
if [ "$mode" = prepare ]; then
  docker image inspect "$img" >/dev/null 2>&1 || { echo "image $img missing: docker build -t $img docker/vla"; return 1; }
  mkdir -p /tmp/vla_prep
  nice -n 19 docker run --rm -v "$hf:/hf" -v "$PWD:/w:ro" -v /tmp/vla_prep:/out "$img" \
    python3 /w/scripts/vla_infer_check.py --device cpu --dtype fp32 --n 2 --warmup 0 --steps 0 --out /out/cpu_dry.json
  return $?
fi
local ts out; ts=$(date -u +%Y%m%d_%H%M%S); out=docs/results/data/vla_infer_check/$ts
if [ "${DRY_RUN:-0}" = 1 ]; then
  echo "dry run: yield_wait; wait_quiet; gpu_lock_acquire gurdy3:vla_infer_check; FETCH=true scripts/start_web_robot.sh (bg, until READY);"
  echo "dry run: 60 s baseline; LLM pings every 5 s; docker run --gpus all $img vla_infer_check.py --dtype bf16, then fp32; stop stack; verdict -> $out"
  return 0
fi
mkdir -p "$out"; local LOG=$out/run.log
log() { echo "$(date -u '+%F %T') UTC $*" | tee -a "$LOG"; }
docker image inspect "$img" >/dev/null 2>&1 || { log "image $img missing: stop"; return 1; }
[ -d "$hf/hub/models--lerobot--smolvla_base" ] || { log "weights not prepared (scripts/vla_infer_check.sh prepare): stop"; return 1; }
source scripts/lib_wait_quiet.sh; source scripts/lib_yield.sh
yield_wait log; wait_quiet log
source scripts/gpu_lock.sh && gpu_lock_acquire "gurdy3:vla_infer_check" || { log "no lock"; return 1; }
log "lock held; commit $(git rev-parse --short HEAD); starting the runtime set"
local SMI=/usr/lib/wsl/lib/nvidia-smi
( while :; do echo "$(date +%s.%N | cut -c1-14),$($SMI --query-gpu=memory.used --format=csv,noheader,nounits | head -1)"; sleep 1; done ) > "$out/gpu_mem.csv" &
local sampler=$!
FETCH=true scripts/start_web_robot.sh > "$out/stack.log" 2>&1 &
local stack=$! t0; t0=$(date +%s)
until grep -q '^READY' "$out/stack.log"; do
  kill -0 "$stack" 2>/dev/null || { log "stack exited before READY"; kill "$sampler"; return 1; }
  [ $(( $(date +%s) - t0 )) -lt 900 ] || { log "no READY in 900 s"; kill -INT "$stack"; wait "$stack"; kill "$sampler"; return 1; }
  sleep 5
done
log "runtime set READY after $(( $(date +%s) - t0 )) s; baseline 60 s"
local b0; b0=$(date +%s); sleep 60; echo "baseline $b0 $(date +%s)" >> "$out/phases.txt"
local ctx; ctx=$(grep -o 'loaded with num_ctx [0-9]*' "$out/stack.log" | tail -1 | awk '{print $4}'); ctx=${ctx:-4096}   # the agent's num_ctx: no model reload
log "LLM pings every 5 s with num_ctx $ctx"
( while :; do curl -s -m 30 "http://localhost:11435/api/generate" -d "{\"model\":\"gurdy-sft-400\",\"prompt\":\"go to room B\",\"stream\":false,\"keep_alive\":\"30m\",\"options\":{\"num_predict\":32,\"num_ctx\":$ctx}}" \
    -o /dev/null -w "%{http_code} %{time_total}\n" >> "$out/llm_pings.txt"; sleep 5; done ) &
local pinger=$! dt s e
for dt in bf16 fp32; do
  s=$(date +%s)
  docker run --rm --gpus all --name gurdy3_vla_check -v "$hf:/hf" -v "$PWD:/w:ro" -v "$PWD/$out:/out" "$img" \
    python3 /w/scripts/vla_infer_check.py --dtype "$dt" --n 100 --warmup 5 --steps 300 --out "/out/$dt.json" >> "$out/vla_$dt.log" 2>&1
  log "$dt rc=$?"; e=$(date +%s); echo "$dt $s $e" >> "$out/phases.txt"
  if [ "$dt" = bf16 ]; then docker ps --format '{{.Names}}' | grep -qx gurdy3_agent && kill -0 "$stack" 2>/dev/null && echo yes > "$out/stack_alive.txt" || echo no > "$out/stack_alive.txt"; fi
done
kill "$pinger" 2>/dev/null
kill -INT "$stack" 2>/dev/null
local w=0                                             # bash runs the stack's INT trap only after its foreground `docker compose run`
while kill -0 "$stack" 2>/dev/null && [ $w -lt 60 ]; do sleep 1; w=$((w + 1)); done      # ends (INC-20261203-13): after 60 s remove
kill -0 "$stack" 2>/dev/null && { log "stack still up after SIGINT + 60 s: docker rm -f gurdy3_agent (the stack's own container)"; docker rm -f gurdy3_agent >/dev/null 2>&1; }
wait "$stack" 2>/dev/null
kill "$sampler" 2>/dev/null
log "stack stopped; $(python3 scripts/vla_infer_verdict.py "$out")"
}
[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }
