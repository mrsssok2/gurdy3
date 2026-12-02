#!/usr/bin/env bash
# Phase 9b v3.4 (far mini cones, 2x input) training ON VAST (CLAUDE.md hard rule 10). Plan + pre-registered rule (fixed before the run):
# docs/results/phase9b_v34_plan.md; decision scripts/p9b_v34_decide.py (acceptance + far +0.10 + coloured -0.02 + LAPTOP latency).
# Same data as v3.3 (no new render): v1 + v2 + v32_body + v32_wrist + v33_far (far listed TWICE = oversampled x2); fine-tune from
# det_v33_s at imgsz 640 (the 320x240 frames upscaled x2), export 512x640. The runtime detector is NOT switched without APPLY=1.
#
#   laptop:  scripts/p9b_v34_vast.sh pack [OUT_DIR]          one upload file p9b_v34_upload.tar (+ .sha256)
#   box:     scripts/p9b_v34_vast.sh box  WORK_DIR           preflight (manifest, nvidia-smi, torch.cuda) -> 1-epoch speed probe ->
#                                                            STOP (y/N, projected hours + cost from PRICE_PER_H) -> EPOCHS from
#                                                            det_v33_s (resumable) -> ONNX 512x640 -> eval -> p9b_v34_results.tar + sha256
#   laptop:  scripts/p9b_v34_vast.sh unpack RESULTS.tar SHA  verify + extract + report (CPU)
#            scripts/p9b_v34_vast.sh bench                   laptop GPU latency of det_v34_s + det_v32_s (UNDER THE LOCK + quiet gate)
#            scripts/p9b_v34_vast.sh decide                  the rule (decision only; APPLY=1 edits detector_node.py)
# Env: EPOCHS (40), BATCH (32), WORKERS (8 on the box), PRICE_PER_H, YES=1 (box: skip the STOP), TORCH_* (as v3.3).
# Body in main() (INC-20261129-12). Never run `box` on the laptop: vision/train.py refuses a Laptop GPU anyway.
main() {
set -uo pipefail
STAGE=${1:-}
EPOCHS=${EPOCHS:-40}; BATCH=${BATCH:-32}; NAME=det_v34_s; OLDM=det_v32_s; BASEM=det_v33_s; IMGSZ=640; EHW="512 640"
SETS_TRAIN="synth_v1 synth_v2 synth_v32_body synth_v32_wrist synth_v33_far"     # = datasets/synth_v12323x.yaml (p9b_v34_night.sh)
SETS_EVAL_ONLY="synth_v3_body synth_v3_wrist"                                  # acceptance sets: test split only
log() { echo "$(date -u +%T) $*"; }
case "$STAGE" in
pack)
  cd "$(dirname "$0")/.."
  OUT=${2:-$HOME/vast_upload/p9b_v34}; mkdir -p "$OUT"
  [ -z "$(git status --porcelain --untracked-files=no)" ] || [ "${ALLOW_DIRTY:-0}" = 1 ] || { echo "refusing: tracked files are modified (the code tar = HEAD)"; return 2; }
  local TO=${TRAIN_ONLY:-0}
  for s in $SETS_TRAIN $SETS_EVAL_ONLY; do [ -f "${DATASETS_ROOT:-datasets}/$s/dataset.yaml" ] || { echo "missing ${DATASETS_ROOT:-datasets}/$s"; return 1; }; done
  [ -f "${BASE_PT:-vision/runs/$BASEM/weights/best.pt}" ] || { echo "missing base weights"; return 1; }
  log "pack -> $OUT (commit $(git rev-parse --short HEAD), TRAIN_ONLY=$TO)"
  git archive --format=tar -o "$OUT/p9b_v34_code.tar" HEAD vision gurdy_core scripts/p9b_v34_vast.sh scripts/p9b_v34_decide.py vision/bench_onnx.py \
    scripts/p9b_report.py docs/results/phase9b_v32_eval_synth_v1.md docs/results/phase9b_v32_eval_synth_v2.md \
    docs/results/phase9b_v32_eval_synth_v3_body.md docs/results/phase9b_v32_eval_synth_v3_wrist.md || { echo "git archive FAILED"; return 1; }
  local list=() s DR=${DATASETS_ROOT:-datasets}
  for s in $SETS_TRAIN; do
    list+=("$s/dataset.yaml")
    [ -f "$DR/$s/classes.json" ] && list+=("$s/classes.json")             # synth_v1 / synth_v2 have none
    if [ "$TO" = 1 ]; then list+=("$s/images/train" "$s/images/val" "$s/labels/train" "$s/labels/val")
    else list+=("$s/images" "$s/labels" "$s/meta/test" "$s/depth/test"); fi
  done
  [ "$TO" = 1 ] || for s in $SETS_EVAL_ONLY; do
    list+=("$s/dataset.yaml" "$s/images/test" "$s/labels/test" "$s/meta/test" "$s/depth/test")
    [ -f "$DR/$s/classes.json" ] && list+=("$s/classes.json")
  done
  nice -n 19 tar -cf "$OUT/p9b_v34_data.tar" -C "${DATASETS_ROOT:-datasets}" "${list[@]}" || return 1
  tar -cf "$OUT/p9b_v34_base.tar" --transform "s|^.*best.pt$|base/${BASEM}_best.pt|" "${BASE_PT:-vision/runs/$BASEM/weights/best.pt}" || return 1
  tar -cf "$OUT/p9b_v34_ref.tar" --transform "s|^.*best.pt$|base/${OLDM}_best.pt|" "${REF_PT:-vision/runs/$OLDM/weights/best.pt}" || return 1
  (cd "$OUT" && sha256sum p9b_v34_code.tar p9b_v34_data.tar p9b_v34_base.tar p9b_v34_ref.tar > p9b_v34_MANIFEST.sha256)
  (cd "$OUT" && tar -cf p9b_v34_upload.tar p9b_v34_MANIFEST.sha256 p9b_v34_code.tar p9b_v34_data.tar p9b_v34_base.tar p9b_v34_ref.tar \
    && rm -f p9b_v34_code.tar p9b_v34_data.tar p9b_v34_base.tar p9b_v34_ref.tar && sha256sum p9b_v34_upload.tar > p9b_v34_upload.tar.sha256) || return 1
  log "done: $OUT/p9b_v34_upload.tar $(du -h "$OUT/p9b_v34_upload.tar" | cut -f1) ($(stat -c %s "$OUT/p9b_v34_upload.tar") bytes)"
  cat "$OUT/p9b_v34_MANIFEST.sha256" "$OUT/p9b_v34_upload.tar.sha256"
  echo "upload:  $OUT/p9b_v34_upload.tar (one file)"
  echo "box 1:   cd /workspace && tar -xf p9b_v34_upload.tar && sha256sum -c p9b_v34_MANIFEST.sha256 && mkdir -p p9b_v34 && tar -xf p9b_v34_code.tar -C p9b_v34"
  echo "box 2:   cd /workspace/p9b_v34 && PRICE_PER_H=<PRICE_PER_H> bash scripts/p9b_v34_vast.sh box /workspace"
  echo "laptop:  scp -P <PORT> root@<HOST>:/workspace/p9b_v34/p9b_v34_results.tar* ~/vast_upload/p9b_v34/ && scripts/p9b_v34_vast.sh unpack ~/vast_upload/p9b_v34/p9b_v34_results.tar <SHA256>"
  ;;
box)
  cd "$(dirname "$0")/.."                                       # = WORK/p9b_v34 (the code tar)
  WORK=${2:?usage: box WORK_DIR (where the 3 tars are)}
  local R=$PWD
  log "1) preflight"
  (cd "$WORK" && sha256sum -c p9b_v34_MANIFEST.sha256) || { echo "manifest check FAILED"; return 1; }
  command -v nvidia-smi >/dev/null && nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader || { echo "PREFLIGHT FAIL: no GPU / nvidia-smi"; return 1; }
  local drv; drv=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -1 | cut -d. -f1)
  [ "${drv:-0}" -ge 550 ] || { echo "PREFLIGHT FAIL: NVIDIA driver $drv < 550 (torch cu124 wheels need >= 550): pick another box"; return 1; }
  df -h "$R" | tail -1
  [ -d datasets/synth_v33_far ] || { mkdir -p datasets && tar -xf "$WORK/p9b_v34_data.tar" -C datasets || return 1; }
  [ -f base/${BASEM}_best.pt ] || tar -xf "$WORK/p9b_v34_base.tar" -C . || return 1
  [ -f base/${OLDM}_best.pt ] || tar -xf "$WORK/p9b_v34_ref.tar" -C . || return 1
  # Templates without torch (2026-12-01 run: installed by hand): same torch as the laptop's vision image (pytorch 2.5.1-cuda12.1); the
  # wheel's CUDA build follows the box driver (cu124 on the 2026-12-01 RTX 4090). Override: TORCH_VERSION / TORCHVISION_VERSION / TORCH_CUDA.
  python3 -c "import torch" 2>/dev/null || pip install -q "torch==${TORCH_VERSION:-2.5.1}" "torchvision==${TORCHVISION_VERSION:-0.20.1}" \
    --index-url https://download.pytorch.org/whl/${TORCH_CUDA:-cu124} || { echo "torch install FAILED"; return 1; }
  python3 -c "import torch; assert torch.cuda.is_available(); print('torch', torch.__version__, 'cuda', torch.version.cuda, torch.cuda.get_device_name(0))" \
    | tee torch_version.txt || return 1
  python3 -c "import ultralytics, sys; sys.exit(ultralytics.__version__ != '8.3.40')" 2>/dev/null || \
    pip install -q ultralytics==8.3.40 onnx==1.17.0 onnxslim==0.1.42 onnxruntime-gpu==1.20.2 opencv-python-headless==4.10.0.84 \
      pyyaml scipy pillow "numpy<2" || return 1
  export PYTHONPATH=$R:$R/gurdy_core
  python3 - "$R/datasets" <<'PY' || return 1
import sys, yaml, pathlib
root = pathlib.Path(sys.argv[1])
for y in root.glob("*/dataset.yaml"):                     # the laptop paths (/home/ubuntu/gurdy2/datasets/...) -> this box
    d = yaml.safe_load(y.read_text()); d["path"] = str(y.parent); y.write_text(yaml.safe_dump(d, sort_keys=False))
sets = ["synth_v1", "synth_v2", "synth_v32_body", "synth_v32_wrist", "synth_v33_far"]
names = yaml.safe_load((root / "synth_v33_far" / "dataset.yaml").read_text())["names"]
(root / "synth_v12323x.yaml").write_text(yaml.safe_dump({"path": str(root), "train": [f"{s}/images/train" for s in sets + ["synth_v33_far"]],
                                                        "val": [f"{s}/images/val" for s in sets], "names": names}, sort_keys=False))
print("dataset yamls rewritten for", root)
PY
  log "2) speed probe: 1 epoch (det_v34_probe, thrown away)"
  local t0 t1 spe
  if [ ! -f vision/runs/$NAME/weights/last.pt ]; then
    t0=$(date +%s)
    python3 vision/train.py --data-yaml datasets/synth_v12323x.yaml --name det_v34_probe --model base/${BASEM}_best.pt --epochs 1 \
      --imgsz $IMGSZ --export-hw $EHW --batch "$BATCH" --workers "${WORKERS:-8}" > probe.log 2>&1 || { tail -20 probe.log; return 1; }
    t1=$(date +%s); spe=$(( t1 - t0 ))
    python3 - "$spe" "$EPOCHS" "${PRICE_PER_H:-}" <<'PY'
import sys
spe, n, price = float(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
h = spe * n / 3600 + 0.25                                # + eval / export / setup margin
print(f"probe: {spe:.0f} s for 1 epoch incl. start-up and export (upper bound per epoch); {n} epochs ~ {h:.2f} h"
      + (f" ~ ${h * float(price):.2f} at ${float(price):.3f}/h" if price else " (set PRICE_PER_H for the cost)"))
PY
    if [ "${YES:-0}" != 1 ]; then read -r -p "STOP: start the full $EPOCHS-epoch run? [y/N] " ok; [ "$ok" = y ] || { echo "stopped by user"; return 3; }; fi
  fi
  log "3) train $NAME: $EPOCHS epochs from $BASEM at imgsz $IMGSZ (resumable)"
  local done_ep=0
  [ -f vision/runs/$NAME/results.csv ] && done_ep=$(tail -n +2 vision/runs/$NAME/results.csv | awk 'NF {n++} END {print n + 0}')
  if [ ! -f models/detector/$NAME.onnx ]; then
    if [ -f vision/runs/$NAME/weights/last.pt ] && [ "$done_ep" -lt "$EPOCHS" ]; then
      python3 vision/resume_train.py --last vision/runs/$NAME/weights/last.pt --workers "${WORKERS:-8}" || return 1
    elif [ ! -f vision/runs/$NAME/weights/last.pt ]; then
      python3 vision/train.py --data-yaml datasets/synth_v12323x.yaml --name $NAME --model base/${BASEM}_best.pt --epochs "$EPOCHS" \
        --imgsz $IMGSZ --export-hw $EHW --patience 40 --batch "$BATCH" --workers "${WORKERS:-8}" || return 1
    fi
    [ -f models/detector/$NAME.onnx ] || python3 vision/train.py --data-yaml datasets/synth_v12323x.yaml --name $NAME \
      --model base/${BASEM}_best.pt --epochs "$EPOCHS" --imgsz $IMGSZ --export-hw $EHW --export-only || return 1
  fi
  mkdir -p docs/results/data/p9b_v34 models/detector
  tr -d '\0' < vision/runs/$NAME/results.csv > docs/results/data/p9b_v34/${NAME}_results.csv
  if [ ! -d datasets/synth_v33_far/images/test ]; then              # TRAIN_ONLY pack: no test splits here -> laptop evals after unpack
    log "4) eval SKIPPED (train-only pack); 5) results tar"
    tar -cf p9b_v34_results.tar vision/runs/$NAME/results.csv vision/runs/$NAME/args.yaml vision/runs/$NAME/weights/best.pt \
      models/detector/$NAME.onnx models/detector/$NAME.json docs/results/data/p9b_v34 probe.log || return 1
    sha256sum p9b_v34_results.tar | tee p9b_v34_results.tar.sha256
    log "DONE on the box. Copy p9b_v34_results.tar back, then: scripts/p9b_v34_vast.sh unpack p9b_v34_results.tar <sha256>"
    return 0
  fi
  log "4) eval (same commands as p9b_v34_night.sh eval)"
  [ -f models/detector/$OLDM.onnx ] || python3 -c "
from ultralytics import YOLO; import shutil
shutil.copy(YOLO('base/${OLDM}_best.pt').export(format='onnx', imgsz=[256, 320], opset=12, simplify=True, dynamic=False, half=False), 'models/detector/$OLDM.onnx')" || return 1
  local d m f
  for d in synth_v1 synth_v2 synth_v3_body synth_v3_wrist synth_v32_body synth_v32_wrist synth_v33_far; do
    f=docs/results/phase9b_v34_eval_$d.md
    [ -f $f ] || python3 vision/eval_detector.py --model models/detector/$NAME.onnx --data datasets/$d --classes v3 --out $f || return 1
  done
  f=docs/results/phase9b_v32_eval_synth_v33_far_v34run.md
  [ -f $f ] || python3 vision/eval_detector.py --model models/detector/$OLDM.onnx --data datasets/synth_v33_far --classes v3 --out $f || return 1
  for m in $NAME $OLDM; do
    [ -f docs/results/phase9b_v34run_recall_by_distance_${m}_far.md ] || python3 vision/recall_by_distance.py --model models/detector/$m.onnx \
      --data datasets/synth_v3_body datasets/synth_v32_body datasets/synth_v32_wrist datasets/synth_v33_far \
      --out docs/results/phase9b_v34run_recall_by_distance_${m}_far.md || return 1
    [ -f docs/results/data/p9b_v34/far_$m.json ] || python3 vision/recall_by_distance.py --model models/detector/$m.onnx --only mini_cone \
      --data datasets/synth_v33_far --json docs/results/data/p9b_v34/far_$m.json --out docs/results/data/p9b_v34/cone_far_$m.md || return 1
    [ -f docs/results/data/p9b_v34/coloured_$m.json ] || python3 vision/recall_by_distance.py --model models/detector/$m.onnx --only mini_cone \
      --data datasets/synth_v32_body datasets/synth_v32_wrist --json docs/results/data/p9b_v34/coloured_$m.json \
      --out docs/results/data/p9b_v34/cone_coloured_$m.md || return 1
  done
  log "5) results tar"
  tar -cf p9b_v34_results.tar vision/runs/$NAME/results.csv vision/runs/$NAME/args.yaml vision/runs/$NAME/weights/best.pt \
    models/detector/$NAME.onnx models/detector/$NAME.json docs/results/phase9b_v34_eval_*.md docs/results/phase9b_v32_eval_synth_v33_far_v34run.md \
    docs/results/phase9b_v34run_recall_by_distance_*_far.md docs/results/data/p9b_v34 probe.log || return 1
  sha256sum p9b_v34_results.tar | tee p9b_v34_results.tar.sha256
  log "DONE on the box. Copy p9b_v34_results.tar back, then: scripts/p9b_v34_vast.sh unpack p9b_v34_results.tar <sha256>"
  ;;
unpack)
  cd "$(dirname "$0")/.."
  local T=${2:?usage: unpack RESULTS.tar SHA256} SHA=${3:?usage: unpack RESULTS.tar SHA256}
  [ "$(sha256sum "$T" | cut -d' ' -f1)" = "$SHA" ] || { echo "sha256 MISMATCH: not extracting"; return 1; }
  tar -tf "$T" | grep -v -E '^(vision/runs/det_v34_s/|models/detector/det_v34_s\.|docs/results/|probe\.log$)' && { echo "unexpected paths in the tar: not extracting"; return 1; }
  [ -f docs/results/data/p9b_v34/decision.json ] && { echo "docs/results/data/p9b_v34/decision.json exists: not overwriting"; return 1; }
  tar -xf "$T" --exclude=probe.log || return 1
  [ -f docs/results/phase9b_v34_eval_synth_v1.md ] || { echo "no box eval in the tar (train-only pack?): run the eval first"; return 1; }
  log "report (CPU): acceptance verdict"
  PYTHONPATH=gurdy_core python3 scripts/p9b_report.py --model $OLDM:docs/results/phase9b_v32_eval --model $NAME:docs/results/phase9b_v34_eval \
    --baseline docs/results/phase9b_eval --out docs/results/phase9b_v32_vs_v34.md --json docs/results/data/p9b_v34/verdict.json || return 1
  log "next: scripts/p9b_v34_vast.sh bench (laptop GPU latency, under the lock), then scripts/p9b_v34_vast.sh decide"
  ;;
bench)
  cd "$(dirname "$0")/.."
  local m O=docs/results/data/p9b_v34
  [ -f models/detector/$NAME.onnx ] && [ -f models/detector/$OLDM.onnx ] || { echo "missing models/detector/$NAME.onnx or $OLDM.onnx"; return 1; }
  source scripts/lib_wait_quiet.sh; wait_quiet log
  for m in $NAME $OLDM; do                                        # the runtime path (OnnxDetector), real 320x240 test frames, CUDA
    [ -f $O/latency_$m.json ] || scripts/gpu_lock.sh run "gurdy3:p9b_v34_bench" -- docker compose run --rm vision \
      python3 vision/bench_onnx.py --model models/detector/$m.onnx --data datasets/synth_v33_far --providers cuda --n 300 --warmup 30 \
      --json $O/latency_$m.json || return 1
  done
  ;;
decide)
  cd "$(dirname "$0")/.."
  local O=docs/results/data/p9b_v34
  python3 scripts/p9b_v34_decide.py --verdict $O/verdict.json --far-new $O/far_$NAME.json --far-old $O/far_$OLDM.json \
    --col-new $O/coloured_$NAME.json --col-old $O/coloured_$OLDM.json --latency $O/latency_$NAME.json --out $O/decision.json \
    $([ "${APPLY:-0}" = 1 ] && echo --apply)
  ;;
*) echo "usage: $0 pack [OUT] | box WORK_DIR | unpack RESULTS.tar SHA256 | bench | decide"; return 2 ;;
esac
}
main "$@"; exit $?
