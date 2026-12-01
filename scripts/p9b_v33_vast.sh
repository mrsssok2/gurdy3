#!/usr/bin/env bash
# Phase 9b v3.3 (far mini cones) training ON VAST (CLAUDE.md hard rule 10: no YOLO training on this laptop; INC-20261201-10).
# The data was rendered on the laptop (datasets/synth_v33_far, 240 scenes, done 2026-12-01). Plan + decision rule:
# docs/results/phase9b_v33_plan.md; the decision (scripts/p9b_v33_decide.py) and the report run on the laptop afterwards.
#
#   laptop:  scripts/p9b_v33_vast.sh pack [OUT_DIR]          tar the datasets (images / labels / meta, depth for test splits only),
#                                                            base weights (det_v32_s) and the code at HEAD + a sha256 manifest,
#                                                            all in ONE upload file p9b_v33_upload.tar (+ .sha256)
#            TRAIN_ONLY=1 ... pack                           smallest pack: train + val splits of the 5 training sets only (no test
#                                                            splits, no meta / depth); the box then skips the eval and the laptop
#                                                            runs it after unpack (p9b_v33_night.sh eval: inference only, lock)
#   box:     scripts/p9b_v33_vast.sh box  WORK_DIR           preflight -> 1-epoch speed probe -> STOP (y/N, projected cost from
#                                                            PRICE_PER_H) -> 40 epochs from det_v32_s (resumable) -> ONNX ->
#                                                            eval -> p9b_v33_results.tar + sha256
#   laptop:  scripts/p9b_v33_vast.sh unpack RESULTS.tar SHA  verify + extract into the repo, [p9b_v33_night.sh eval if the box did
#                                                            not eval], then p9b_v33_night.sh report + decide
#                                                            (CPU only; the runtime detector is NOT switched without APPLY=1)
# Env: EPOCHS (40), BATCH (32), WORKERS (4 on the box), PRICE_PER_H (box, $/h, for the STOP line), YES=1 (box: skip the STOP).
# Body in main() (INC-20261129-12). Never run `box` on the laptop: vision/train.py refuses a Laptop GPU anyway.
main() {
set -uo pipefail
STAGE=${1:-}
EPOCHS=${EPOCHS:-40}; BATCH=${BATCH:-32}; NAME=det_v33_s; OLDM=det_v32_s
SETS_TRAIN="synth_v1 synth_v2 synth_v32_body synth_v32_wrist synth_v33_far"     # = datasets/synth_v12323.yaml (p9b_v33_night.sh)
SETS_EVAL_ONLY="synth_v3_body synth_v3_wrist"                                  # acceptance sets: test split only
log() { echo "$(date -u +%T) $*"; }
case "$STAGE" in
pack)
  cd "$(dirname "$0")/.."
  OUT=${2:-$HOME/vast_upload/p9b_v33}; mkdir -p "$OUT"
  [ -z "$(git status --porcelain --untracked-files=no)" ] || [ "${ALLOW_DIRTY:-0}" = 1 ] || { echo "refusing: tracked files are modified (the code tar = HEAD)"; return 2; }
  local TO=${TRAIN_ONLY:-0}
  for s in $SETS_TRAIN $SETS_EVAL_ONLY; do [ -f "${DATASETS_ROOT:-datasets}/$s/dataset.yaml" ] || { echo "missing ${DATASETS_ROOT:-datasets}/$s"; return 1; }; done
  [ -f "${BASE_PT:-vision/runs/$OLDM/weights/best.pt}" ] || { echo "missing base weights"; return 1; }
  log "pack -> $OUT (commit $(git rev-parse --short HEAD), TRAIN_ONLY=$TO)"
  git archive --format=tar -o "$OUT/p9b_v33_code.tar" HEAD vision gurdy_core scripts/p9b_v33_vast.sh scripts/p9b_v33_decide.py \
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
  nice -n 19 tar -cf "$OUT/p9b_v33_data.tar" -C "${DATASETS_ROOT:-datasets}" "${list[@]}" || return 1
  tar -cf "$OUT/p9b_v33_base.tar" --transform "s|^.*best.pt$|base/${OLDM}_best.pt|" "${BASE_PT:-vision/runs/$OLDM/weights/best.pt}" || return 1
  (cd "$OUT" && sha256sum p9b_v33_code.tar p9b_v33_data.tar p9b_v33_base.tar > p9b_v33_MANIFEST.sha256)
  (cd "$OUT" && tar -cf p9b_v33_upload.tar p9b_v33_MANIFEST.sha256 p9b_v33_code.tar p9b_v33_data.tar p9b_v33_base.tar \
    && rm -f p9b_v33_code.tar p9b_v33_data.tar p9b_v33_base.tar && sha256sum p9b_v33_upload.tar > p9b_v33_upload.tar.sha256) || return 1
  log "done: $OUT/p9b_v33_upload.tar $(du -h "$OUT/p9b_v33_upload.tar" | cut -f1) ($(stat -c %s "$OUT/p9b_v33_upload.tar") bytes)"
  cat "$OUT/p9b_v33_MANIFEST.sha256" "$OUT/p9b_v33_upload.tar.sha256"
  echo "upload:  $OUT/p9b_v33_upload.tar (one file)"
  echo "box 1:   cd /workspace && tar -xf p9b_v33_upload.tar && sha256sum -c p9b_v33_MANIFEST.sha256 && mkdir -p p9b_v33 && tar -xf p9b_v33_code.tar -C p9b_v33"
  echo "box 2:   cd /workspace/p9b_v33 && PRICE_PER_H=<PRICE_PER_H> bash scripts/p9b_v33_vast.sh box /workspace"
  echo "laptop:  scp -P <PORT> root@<HOST>:/workspace/p9b_v33/p9b_v33_results.tar* ~/vast_upload/p9b_v33/ && scripts/p9b_v33_vast.sh unpack ~/vast_upload/p9b_v33/p9b_v33_results.tar <SHA256>"
  ;;
box)
  cd "$(dirname "$0")/.."                                       # = WORK/p9b_v33 (the code tar)
  WORK=${2:?usage: box WORK_DIR (where the 3 tars are)}
  local R=$PWD
  log "1) preflight"
  (cd "$WORK" && sha256sum -c p9b_v33_MANIFEST.sha256) || { echo "manifest check FAILED"; return 1; }
  command -v nvidia-smi >/dev/null && nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader || { echo "no GPU"; return 1; }
  df -h "$R" | tail -1
  [ -d datasets/synth_v33_far ] || { mkdir -p datasets && tar -xf "$WORK/p9b_v33_data.tar" -C datasets || return 1; }
  [ -f base/${OLDM}_best.pt ] || tar -xf "$WORK/p9b_v33_base.tar" -C . || return 1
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
(root / "synth_v12323.yaml").write_text(yaml.safe_dump({"path": str(root), "train": [f"{s}/images/train" for s in sets],
                                                        "val": [f"{s}/images/val" for s in sets], "names": names}, sort_keys=False))
print("dataset yamls rewritten for", root)
PY
  log "2) speed probe: 1 epoch (det_v33_probe, thrown away)"
  local t0 t1 spe
  if [ ! -f vision/runs/$NAME/weights/last.pt ]; then
    t0=$(date +%s)
    python3 vision/train.py --data-yaml datasets/synth_v12323.yaml --name det_v33_probe --model base/${OLDM}_best.pt --epochs 1 \
      --batch "$BATCH" --workers "${WORKERS:-4}" > probe.log 2>&1 || { tail -20 probe.log; return 1; }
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
  log "3) train $NAME: $EPOCHS epochs from $OLDM (resumable)"
  local done_ep=0
  [ -f vision/runs/$NAME/results.csv ] && done_ep=$(tail -n +2 vision/runs/$NAME/results.csv | awk 'NF {n++} END {print n + 0}')
  if [ ! -f models/detector/$NAME.onnx ]; then
    if [ -f vision/runs/$NAME/weights/last.pt ] && [ "$done_ep" -lt "$EPOCHS" ]; then
      python3 vision/resume_train.py --last vision/runs/$NAME/weights/last.pt --workers "${WORKERS:-4}" || return 1
    elif [ ! -f vision/runs/$NAME/weights/last.pt ]; then
      python3 vision/train.py --data-yaml datasets/synth_v12323.yaml --name $NAME --model base/${OLDM}_best.pt --epochs "$EPOCHS" \
        --patience 40 --batch "$BATCH" --workers "${WORKERS:-4}" || return 1
    fi
    [ -f models/detector/$NAME.onnx ] || python3 vision/train.py --data-yaml datasets/synth_v12323.yaml --name $NAME \
      --model base/${OLDM}_best.pt --epochs "$EPOCHS" --export-only || return 1
  fi
  mkdir -p docs/results/data/p9b_v33 models/detector
  tr -d '\0' < vision/runs/$NAME/results.csv > docs/results/data/p9b_v33/${NAME}_results.csv
  if [ ! -d datasets/synth_v33_far/images/test ]; then              # TRAIN_ONLY pack: no test splits here -> laptop evals after unpack
    log "4) eval SKIPPED (train-only pack); 5) results tar"
    tar -cf p9b_v33_results.tar vision/runs/$NAME/results.csv vision/runs/$NAME/args.yaml vision/runs/$NAME/weights/best.pt \
      models/detector/$NAME.onnx models/detector/$NAME.json docs/results/data/p9b_v33 probe.log || return 1
    sha256sum p9b_v33_results.tar | tee p9b_v33_results.tar.sha256
    log "DONE on the box. Copy p9b_v33_results.tar back, then: scripts/p9b_v33_vast.sh unpack p9b_v33_results.tar <sha256>"
    return 0
  fi
  log "4) eval (same commands as p9b_v33_night.sh eval)"
  [ -f models/detector/$OLDM.onnx ] || python3 -c "
from ultralytics import YOLO; import shutil
shutil.copy(YOLO('base/${OLDM}_best.pt').export(format='onnx', imgsz=[256, 320], opset=12, simplify=True, dynamic=False, half=False), 'models/detector/$OLDM.onnx')" || return 1
  local d m f
  for d in synth_v1 synth_v2 synth_v3_body synth_v3_wrist synth_v32_body synth_v32_wrist synth_v33_far; do
    f=docs/results/phase9b_v33_eval_$d.md
    [ -f $f ] || python3 vision/eval_detector.py --model models/detector/$NAME.onnx --data datasets/$d --classes v3 --out $f || return 1
  done
  f=docs/results/phase9b_v32_eval_synth_v33_far.md
  [ -f $f ] || python3 vision/eval_detector.py --model models/detector/$OLDM.onnx --data datasets/synth_v33_far --classes v3 --out $f || return 1
  for m in $NAME $OLDM; do
    [ -f docs/results/phase9b_recall_by_distance_${m}_far.md ] || python3 vision/recall_by_distance.py --model models/detector/$m.onnx \
      --data datasets/synth_v3_body datasets/synth_v32_body datasets/synth_v32_wrist datasets/synth_v33_far \
      --out docs/results/phase9b_recall_by_distance_${m}_far.md || return 1
    [ -f docs/results/data/p9b_v33/far_$m.json ] || python3 vision/recall_by_distance.py --model models/detector/$m.onnx --only mini_cone \
      --data datasets/synth_v33_far --json docs/results/data/p9b_v33/far_$m.json --out docs/results/data/p9b_v33/cone_far_$m.md || return 1
    [ -f docs/results/data/p9b_v33/coloured_$m.json ] || python3 vision/recall_by_distance.py --model models/detector/$m.onnx --only mini_cone \
      --data datasets/synth_v32_body datasets/synth_v32_wrist --json docs/results/data/p9b_v33/coloured_$m.json \
      --out docs/results/data/p9b_v33/cone_coloured_$m.md || return 1
  done
  log "5) results tar"
  tar -cf p9b_v33_results.tar vision/runs/$NAME/results.csv vision/runs/$NAME/args.yaml vision/runs/$NAME/weights/best.pt \
    models/detector/$NAME.onnx models/detector/$NAME.json docs/results/phase9b_v33_eval_*.md docs/results/phase9b_v32_eval_synth_v33_far.md \
    docs/results/phase9b_recall_by_distance_*_far.md docs/results/data/p9b_v33 probe.log || return 1
  sha256sum p9b_v33_results.tar | tee p9b_v33_results.tar.sha256
  log "DONE on the box. Copy p9b_v33_results.tar back, then: scripts/p9b_v33_vast.sh unpack p9b_v33_results.tar <sha256>"
  ;;
unpack)
  cd "$(dirname "$0")/.."
  local T=${2:?usage: unpack RESULTS.tar SHA256} SHA=${3:?usage: unpack RESULTS.tar SHA256}
  [ "$(sha256sum "$T" | cut -d' ' -f1)" = "$SHA" ] || { echo "sha256 MISMATCH: not extracting"; return 1; }
  tar -tf "$T" | grep -v -E '^(vision/runs/det_v33_s/|models/detector/det_v33_s\.|docs/results/|probe\.log$)' && { echo "unexpected paths in the tar: not extracting"; return 1; }
  tar -xf "$T" --exclude=probe.log || return 1
  if [ ! -f docs/results/phase9b_v33_eval_synth_v1.md ]; then       # train-only pack: eval here (inference only; lock + quiet gate)
    log "extracted; no eval from the box -> p9b_v33_night.sh eval on this laptop"
    scripts/p9b_v33_night.sh eval || return 1
  fi
  log "report + decide (CPU, decision only unless APPLY=1)"
  scripts/p9b_v33_night.sh report && scripts/p9b_v33_night.sh decide
  ;;
*) echo "usage: $0 pack [OUT] | box WORK_DIR | unpack RESULTS.tar SHA256"; return 2 ;;
esac
}
main "$@"; exit $?
