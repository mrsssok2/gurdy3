#!/usr/bin/env bash
# VLN planner fine-tune ON VAST (docs/results/vln_sft_plan.md; PREPARED 2026-12-01, NOT run). A new LoRA on top of gurdy-sft-400
# (Qwen3-1.7B + the sft_v1 step-400 adapter, merged) trained on synthetic instruction -> plan pairs (brain/data/vln_sft_v1, made on the
# laptop by brain/data_gen/vln_pairs.py). Data travels like v3.3: ONE small upload file on Google Drive, the box downloads it itself;
# the base model comes from Hugging Face on the box and must match the laptop's ~/hf_models/Qwen3-1.7B byte for byte (sha256 list).
#
#   laptop:  scripts/vln_sft_vast.sh pack [OUT]            data + sft_v1 adapter + code at HEAD + base sha256 list -> vln_sft_upload.tar
#   box:     scripts/vln_sft_vast.sh box WORK              preflight -> base download + sha check -> merge sft-400 -> 10-step speed probe
#                                                          -> STOP (y/N, projected cost from PRICE_PER_H) -> train (resumable) -> merge ->
#                                                          GGUF Q4_K_M (llama.cpp b12494, sha-pinned) -> vln_sft_results.tar + sha256
#   laptop:  scripts/vln_sft_vast.sh unpack TAR SHA        verify + extract (allow-listed paths only)
#   laptop:  scripts/vln_sft_vast.sh eval                  CPU-only Ollama on its own port (nice 19, no GPU, no lock): DEV 46 + DEV
#                                                          episodes + regression v1 / v2 for gurdy-sft-400 AND gurdy-vln-v1, then the
#                                                          pre-registered decision (decision only; nothing switches the planner model)
# Env: VERSION (v1 | v2), EPOCHS (v1 2, v2 1), PRICE_PER_H, YES=1 (box: skip the STOP), TORCH_VERSION / TORCH_CUDA, EVAL_PORT (11437),
#      RCLONE_CONFIG_GDRIVE_TOKEN (box, optional: results to Google Drive; see rclone_upload), RCLONE_ZIP_SHA.
# Body in main() (INC-20261129-12). Eval sets: DEV + regression only (never blind / held-out files).
main() {
set -uo pipefail
STAGE=${1:-}
# VERSION=v1 (default, unchanged) | v2 (docs/results/vln_sft_v2_proposal.md: agent data mixed in -> max-len 3328, micro 4, lr 1e-4,
# <= 1 epoch, val every 50 steps on the whole 400-row val, early stop after 3 evals without a new best, the BEST checkpoint is merged)
VERSION=${VERSION:-v1}; SFT_RUN=brain/runs/sft_v1
if [ "$VERSION" = v2 ]; then
  NAME=vln_sft_v2; MODEL_NAME=gurdy-vln-v2; DATA=brain/data/vln_sft_v2; EPOCHS=${EPOCHS:-1}; MAXLEN=3328; MICRO=4; ADAPTER_SUB=best
  TRAIN_EXTRA=(--lr 1e-4 --eval-every 50 --eval-n 400 --early-stop-patience 3); META=gen_meta.json
else
  NAME=vln_sft_v1; MODEL_NAME=gurdy-vln-v1; DATA=brain/data/vln_sft_v1; EPOCHS=${EPOCHS:-2}; MAXLEN=1536; MICRO=8; ADAPTER_SUB=""
  TRAIN_EXTRA=(); META=gen_meta.json
fi
RCLONE_VERSION=v1.68.2
LLAMA_TAG=b12494; LLAMA_SHA=b40d84985b98330ca2d51c6eef3ead6e7ec1aae2af97f7452af708e5900e2fcb      # = scripts/build_gguf.sh
log() { echo "$(date -u +%T) $*"; }
# Results straight to Google Drive (optional, box only). The token lives ONLY in the env var RCLONE_CONFIG_GDRIVE_TOKEN (pasted with
# `read -rs`, never echoed); rclone builds the remote `gdrive:` from env vars and `--config /dev/null` keeps its config in memory
# (rclone docs), so a refreshed token is never written to disk. Scope drive.file = only files rclone itself created. rclone
# $RCLONE_VERSION zip checked against the release's SHA256SUMS (or RCLONE_ZIP_SHA when set).
rclone_upload() {
  { set +x; } 2>/dev/null
  local d=rclone-$RCLONE_VERSION-linux-amd64
  if [ ! -x $d/rclone ]; then
    curl -fsSL -o rclone.zip https://downloads.rclone.org/$RCLONE_VERSION/$d.zip || return 1
    local want=${RCLONE_ZIP_SHA:-$(curl -fsSL https://downloads.rclone.org/$RCLONE_VERSION/SHA256SUMS | awk -v f="$d.zip" '$2 == f {print $1}')}
    [ -n "$want" ] && echo "$want  rclone.zip" | sha256sum -c - || { echo "rclone zip sha256 mismatch"; return 1; }
    python3 -c "import zipfile; zipfile.ZipFile('rclone.zip').extractall('.')" && chmod +x $d/rclone || return 1
  fi
  RCLONE_CONFIG_GDRIVE_TYPE=drive RCLONE_CONFIG_GDRIVE_SCOPE=drive.file \
    $d/rclone --config /dev/null copy --progress ${NAME}_results.tar ${NAME}_results.tar.sha256 gdrive:gurdy_vast/$NAME/ || return 1
  log "uploaded to Google Drive: gurdy_vast/$NAME/${NAME}_results.tar (+ .sha256). The box can be destroyed after you check it there."
}
case "$STAGE" in
pack)
  cd "$(dirname "$0")/.."
  local OUT=${2:-$HOME/vast_upload/$NAME} HF=${HF_BASE:-$HOME/hf_models/Qwen3-1.7B}; mkdir -p "$OUT"
  [ -z "$(git status --porcelain --untracked-files=no)" ] || [ "${ALLOW_DIRTY:-0}" = 1 ] || { echo "refusing: tracked files are modified (the code tar = HEAD)"; return 2; }
  for f in train.jsonl val.jsonl $META; do [ -f "${DATA_DIR:-$DATA}/$f" ] || { echo "missing ${DATA_DIR:-$DATA}/$f (run brain/data_gen/vln_pairs.py first)"; return 1; }; done
  for f in adapter_model.safetensors adapter_config.json; do [ -f "${SFT_DIR:-$SFT_RUN}/$f" ] || { echo "missing ${SFT_DIR:-$SFT_RUN}/$f"; return 1; }; done
  [ -f "$HF/config.json" ] || { echo "missing base model $HF"; return 1; }
  log "pack -> $OUT (commit $(git rev-parse --short HEAD))"
  git archive --format=tar -o "$OUT/${NAME}_code.tar" HEAD brain/train brain/vln brain/tools/Modelfile.sft scripts/vln_sft_vast.sh || { echo "git archive FAILED"; return 1; }
  tar -cf "$OUT/${NAME}_data.tar" --transform "s|^[^/]*|data|" -C "$(dirname "${DATA_DIR:-$DATA}")" "$(basename "${DATA_DIR:-$DATA}")" || return 1
  tar -cf "$OUT/${NAME}_sft400.tar" --transform "s|^[^/]*|sft400|" -C "$(dirname "${SFT_DIR:-$SFT_RUN}")" \
    "$(basename "${SFT_DIR:-$SFT_RUN}")/adapter_model.safetensors" "$(basename "${SFT_DIR:-$SFT_RUN}")/adapter_config.json" || return 1
  (cd "$HF" && nice -n 19 ionice -c3 sha256sum $(ls | grep -v -E '^(README.md|LICENSE)$') > "$OUT/base_sha256.txt") || return 1
  (cd "$OUT" && sha256sum ${NAME}_code.tar ${NAME}_data.tar ${NAME}_sft400.tar base_sha256.txt > ${NAME}_MANIFEST.sha256 \
    && tar -cf ${NAME}_upload.tar ${NAME}_MANIFEST.sha256 ${NAME}_code.tar ${NAME}_data.tar ${NAME}_sft400.tar base_sha256.txt \
    && rm -f ${NAME}_code.tar ${NAME}_data.tar ${NAME}_sft400.tar base_sha256.txt && sha256sum ${NAME}_upload.tar > ${NAME}_upload.tar.sha256) || return 1
  log "done: $OUT/${NAME}_upload.tar $(du -h "$OUT/${NAME}_upload.tar" | cut -f1)"; cat "$OUT/${NAME}_upload.tar.sha256"
  echo "box:  pip install -q gdown==5.2.0 && gdown FILE_ID -O ${NAME}_upload.tar && echo '<SHA256>  ${NAME}_upload.tar' | sha256sum -c - \\"
  echo "      && tar -xf ${NAME}_upload.tar && sha256sum -c ${NAME}_MANIFEST.sha256 && mkdir -p $NAME && tar -xf ${NAME}_code.tar -C $NAME \\"
  echo "      && cd $NAME && VERSION=$VERSION PRICE_PER_H=<PRICE_PER_H> bash scripts/vln_sft_vast.sh box /workspace"
  ;;
box)
  cd "$(dirname "$0")/.."                                       # = WORK/vln_sft_v1 (the code tar)
  local WORK=${2:?usage: box WORK_DIR (where the tars are)} R=$PWD
  log "1) preflight"
  (cd "$WORK" && sha256sum -c ${NAME}_MANIFEST.sha256) || { echo "manifest check FAILED"; return 1; }
  command -v nvidia-smi >/dev/null && nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader || { echo "no GPU"; return 1; }
  [ -d data ] || tar -xf "$WORK/${NAME}_data.tar" -C . || return 1
  [ -d sft400 ] || tar -xf "$WORK/${NAME}_sft400.tar" -C . || return 1
  python3 -c "import torch" 2>/dev/null || pip install -q "torch==${TORCH_VERSION:-2.5.1}" --index-url https://download.pytorch.org/whl/${TORCH_CUDA:-cu124} \
    || { echo "torch install FAILED"; return 1; }
  pip install -q transformers==4.51.3 peft==0.15.2 accelerate==1.6.0 bitsandbytes==0.45.5 sentencepiece safetensors "numpy<2" \
    huggingface_hub==0.30.2 || return 1                                # = docker/brain_train/Dockerfile pins (+ hub for the download)
  python3 -c "import torch, transformers, peft; assert torch.cuda.is_available(); print('torch', torch.__version__, 'cuda', torch.version.cuda,
torch.cuda.get_device_name(0), 'transformers', transformers.__version__, 'peft', peft.__version__)" | tee versions.txt || return 1
  log "2) base model (Hugging Face) = the laptop's, byte for byte"
  [ -f base/config.json ] || python3 -c "from huggingface_hub import snapshot_download as s; s('Qwen/Qwen3-1.7B', local_dir='base')" || return 1
  (cd base && sha256sum -c "$WORK/base_sha256.txt") || { echo "base model differs from the laptop's: STOP"; return 1; }
  log "3) merge gurdy-sft-400 (sft_v1 step 400) into the base -> base_sft400 (bf16)"
  [ -f base_sft400/config.json ] || python3 - <<'PY' || return 1
import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer
m = AutoModelForCausalLM.from_pretrained("base", torch_dtype=torch.bfloat16)
m = PeftModel.from_pretrained(m, "sft400").merge_and_unload()
m.save_pretrained("base_sft400", safe_serialization=True); AutoTokenizer.from_pretrained("base").save_pretrained("base_sft400")
PY
  local SFT=(python3 -u brain/train/sft.py --data data --model base_sft400 --tokenizer base_sft400 --max-len $MAXLEN --accum 16 --micro $MICRO)
  if [ ! -f runs/$NAME/status.txt ]; then
    log "4) speed probe: 10 steps (runs/vln_sft_probe, thrown away)"
    local t0=$(date +%s)
    "${SFT[@]}" --out runs/vln_sft_probe --max-steps 10 --eval-every 1000 > probe.log 2>&1 || { tail -20 probe.log; return 1; }
    python3 - "$(( $(date +%s) - t0 ))" "$EPOCHS" "${PRICE_PER_H:-}" <<'PY'
import json, sys
spe10, ep, price = float(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
n = sum(1 for l in open("data/train.jsonl") if l.strip())
steps = ep * n / 16
h = spe10 / 10 * steps / 3600 + 0.4                       # + merge / GGUF / setup margin
print(f"probe: {spe10:.0f} s for 10 steps incl. start-up (upper bound); {steps:.0f} steps ~ {h:.2f} h"
      + (f" ~ ${h * float(price):.2f} at ${float(price):.3f}/h" if price else " (set PRICE_PER_H for the cost)"))
PY
    if [ "${YES:-0}" != 1 ]; then read -r -p "STOP: start the full run ($EPOCHS epochs)? [y/N] " ok; [ "$ok" = y ] || { echo "stopped by user"; return 3; }; fi
  fi
  log "5) train $NAME (resumable: the same command continues from the last save)"
  grep -q '^DONE' runs/$NAME/status.txt 2>/dev/null || "${SFT[@]}" --out runs/$NAME --epochs "$EPOCHS" --save-every 50 "${TRAIN_EXTRA[@]}" 2>&1 | tee -a train.log
  grep -q '^DONE' runs/$NAME/status.txt || { echo "training not DONE: $(cat runs/$NAME/status.txt 2>/dev/null)"; return 1; }
  log "6) merge + GGUF Q4_K_M (llama.cpp $LLAMA_TAG)"
  [ -z "$ADAPTER_SUB" ] || [ -f "runs/$NAME/$ADAPTER_SUB/adapter_model.safetensors" ] || { echo "no runs/$NAME/$ADAPTER_SUB adapter"; return 1; }
  [ -f merged/config.json ] || python3 - "$NAME${ADAPTER_SUB:+/$ADAPTER_SUB}" <<'PY' || return 1
import sys, torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer
m = AutoModelForCausalLM.from_pretrained("base_sft400", torch_dtype=torch.bfloat16)
m = PeftModel.from_pretrained(m, f"runs/{sys.argv[1]}").merge_and_unload()
m.save_pretrained("merged", safe_serialization=True); AutoTokenizer.from_pretrained("base_sft400").save_pretrained("merged")
PY
  if [ ! -f $MODEL_NAME-q4km.gguf ]; then
    [ -f llama.tar.gz ] || curl -fsSL -o llama.tar.gz https://github.com/ggml-org/llama.cpp/archive/refs/tags/$LLAMA_TAG.tar.gz || return 1
    echo "$LLAMA_SHA  llama.tar.gz" | sha256sum -c - || { echo "llama.cpp tarball sha MISMATCH"; return 1; }
    [ -d llama.cpp-$LLAMA_TAG ] || tar -xzf llama.tar.gz || return 1
    command -v cmake >/dev/null || { apt-get update -qq && apt-get install -y -qq cmake build-essential; } || return 1
    (cd llama.cpp-$LLAMA_TAG && cmake -B build -DGGML_CUDA=OFF -DLLAMA_CURL=OFF > /dev/null && cmake --build build -j --target llama-quantize > /dev/null) || return 1
    pip install -q -e llama.cpp-$LLAMA_TAG/gguf-py || return 1
    python3 llama.cpp-$LLAMA_TAG/convert_hf_to_gguf.py merged --outtype f16 --outfile $MODEL_NAME-f16.gguf || return 1
    llama.cpp-$LLAMA_TAG/build/bin/llama-quantize $MODEL_NAME-f16.gguf $MODEL_NAME-q4km.gguf Q4_K_M || return 1
  fi
  log "7) results tar"
  tar -cf ${NAME}_results.tar --transform "s|^runs/$NAME|brain/runs/$NAME|;s|^$MODEL_NAME-q4km.gguf|models/llm/$MODEL_NAME-q4km.gguf|;s|^\(versions.txt\|probe.log\|train.log\)$|brain/runs/$NAME/box_\1|" \
    runs/$NAME/adapter_model.safetensors runs/$NAME/adapter_config.json runs/$NAME/log.jsonl runs/$NAME/status.txt \
    $( [ -n "$ADAPTER_SUB" ] && echo runs/$NAME/$ADAPTER_SUB/adapter_model.safetensors runs/$NAME/$ADAPTER_SUB/adapter_config.json ) \
    $MODEL_NAME-q4km.gguf versions.txt probe.log train.log || return 1
  sha256sum ${NAME}_results.tar | tee ${NAME}_results.tar.sha256
  if [ -n "${RCLONE_CONFIG_GDRIVE_TOKEN:-}" ]; then rclone_upload || log "rclone upload FAILED: download the results tar by hand"; fi
  log "DONE on the box. Copy ${NAME}_results.tar back, then: scripts/vln_sft_vast.sh unpack ${NAME}_results.tar <sha256>"
  ;;
unpack)
  cd "$(dirname "$0")/.."
  local T=${2:?usage: unpack RESULTS.tar SHA256} SHA=${3:?usage: unpack RESULTS.tar SHA256}
  [ "$(sha256sum "$T" | cut -d' ' -f1)" = "$SHA" ] || { echo "sha256 MISMATCH: not extracting"; return 1; }
  tar -tf "$T" | grep -v -E "^(brain/runs/$NAME/|models/llm/$MODEL_NAME-q4km\.gguf$)" && { echo "unexpected paths in the tar: not extracting"; return 1; }
  [ -e brain/runs/$NAME ] && { echo "brain/runs/$NAME exists: not overwriting"; return 1; }
  tar -xf "$T" || return 1
  log "extracted. Next: scripts/vln_sft_vast.sh eval (CPU-only Ollama, no lock)"
  ;;
eval)
  cd "$(dirname "$0")/.."
  local P=${EVAL_PORT:-11437} OUTD=docs/results/data/$NAME OB=${OLLAMA_BIN:-$HOME/ollama/bin/ollama} G=models/llm/$MODEL_NAME-q4km.gguf
  [ -f "$G" ] || { echo "missing $G (unpack first)"; return 1; }
  mkdir -p "$OUTD"
  export OLLAMA_HOST=127.0.0.1:$P OLLAMA_URL=http://127.0.0.1:$P
  CUDA_VISIBLE_DEVICES="" OLLAMA_LLM_LIBRARY=cpu OLLAMA_MODELS=${OLLAMA_MODELS:-$HOME/ollama_models} \
    nice -n 19 env -u LD_LIBRARY_PATH "$OB" serve > "$OUTD/ollama_cpu.log" 2>&1 &
  local OPID=$!; log "CPU-only Ollama pid $OPID on :$P"
  for i in $(seq 60); do curl -fs "http://127.0.0.1:$P/api/tags" > /dev/null && break; sleep 1; done
  sed "s|^FROM .*|FROM $PWD/$G|" brain/tools/Modelfile.sft > "$OUTD/Modelfile" && "$OB" create $MODEL_NAME -f "$OUTD/Modelfile" > /dev/null || { kill "$OPID"; return 1; }
  local PY=${PY:-$HOME/projects/.venv-gurdy3/bin/python} m fx=()
  for f in stop_goal vocab_phrases via_first strict_handoff avoid_by_code goal_role room_hysteresis nav_lexicon passing_after_goal quiet_repair; do fx+=(--fix "$f"); done
  for m in gurdy-sft-400 $MODEL_NAME; do                                  # both models, same code, same run (never copied numbers)
    PYTHONPATH=gurdy_core nice -n 19 "$PY" -m brain.eval.vln_dev --model $m --no-fallback --repair-final-pass "${fx[@]}" --out "$OUTD/dev46_alone_$m.json"
    PYTHONPATH=gurdy_core nice -n 19 "$PY" -m brain.eval.vln_dev --model $m --repair-final-pass "${fx[@]}" --out "$OUTD/dev46_fallback_$m.json"
    for s in vln_episodes_dev vln_regression_v1 vln_regression_v2; do
      PYTHONPATH=gurdy_core nice -n 19 "$PY" -m brain.eval.vln_offline_suite brain/eval/$s.yaml --model $m --repair-final-pass --codes-from-verdicts \
        "${fx[@]}" --out "$OUTD/${s}_$m.json"
    done
  done
  ps -o pid=,args= -p "$OPID" | grep -q "ollama serve" && kill "$OPID"; log "stopped CPU Ollama pid $OPID"
  log "decision (docs/results/vln_sft_plan.md, rule fixed before any result): compare $OUTD/*_gurdy-sft-400.json vs *_$MODEL_NAME.json"
  ;;
*) echo "usage: $0 pack [OUT] | box WORK_DIR | unpack RESULTS.tar SHA256 | eval"; return 2 ;;
esac
}
main "$@"; exit $?
