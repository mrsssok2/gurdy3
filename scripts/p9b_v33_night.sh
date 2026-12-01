#!/usr/bin/env bash
# Phase 9b v3.3 (prepared 2026-12-01, NOT run): mini cones seen from FAR. Plan + numbers: docs/results/phase9b_v33_plan.md.
# Why: det_v32_s mini-cone (small-class) recall on the body test sets is 90 % at 1-2 m but 61 % at 2-3 m and 21 % beyond 3 m, and the
# v3-body sampler only ever put the body camera 0.3-2.0 m from a small object; fetch searches see cones from 2-3.5 m
# (mini_cone_3: seen orange only 6x in a 468 s search, overnight_1129). v3.3 = NEW body scenes (profile v3-body-far: >= 2 coloured
# mini cones per scene, 70 % of small-object views at 1.5-3.5 m), added to the v3.2 training mix; det_v32_s fine-tuned for a FIXED
# number of epochs (resumable), evaluated, switched only by scripts/p9b_v33_decide.py (acceptance + far gain + no coloured regression).
#   nohup scripts/p9b_v33_night.sh all > /tmp/p9b_v33.out 2>&1 &         (waits for lock free + load1 < 8 for 5 min, then holds the lock)
#   scripts/p9b_v33_night.sh plan|render|train|eval|report|decide|all     (every stage resumable / idempotent)
#   env: SCENES (240), EPOCHS (40), TRAIN_WORKERS (2, INC-20261129-01), APPLY=1 (decide edits detector_node.py; default decision only)
# Exit: render 2 = aborted (too many failed scenes); train 1 = no det_v33_s.onnx; eval / report 1 = missing model / inputs.
# Body in main() (INC-20261129-12). Do not edit while it runs.
main() {
set -uo pipefail
cd "$(dirname "$0")/.."
STAGE=${1:-all}
case "$STAGE" in all|plan|render|train|eval|report|decide) ;; *) echo "usage: $0 [all|plan|render|train|eval|report|decide]"; exit 2 ;; esac
log() { echo "$(date -u +%T) $*"; }
want() { [ "$STAGE" = all ] || [ "$STAGE" = "$1" ]; }
if [ "$STAGE" != report ] && [ "$STAGE" != decide ]; then
  source scripts/lib_wait_quiet.sh; wait_quiet log
  source scripts/gpu_lock.sh && gpu_lock_acquire "gurdy3:$(basename "$0")" || exit 1   # shared GPU lock for the whole run
  if docker ps -q | grep -q .; then log "docker ps not empty: not starting"; docker ps --format '  {{.Names}}'; exit 1; fi
fi
run_sim() { docker compose run --rm -T sim "$@"; }
run_vis() { docker compose --profile vision run --rm -T vision "$@"; }
SCENES=${SCENES:-240}; EPOCHS=${EPOCHS:-40}; TRAIN_WORKERS=${TRAIN_WORKERS:-2}
NAME=det_v33_s; OLDM=det_v32_s; BASE=vision/runs/det_v32_s/weights/best.pt; RUN=vision/runs/$NAME
FAR=datasets/synth_v33_far; YAML=datasets/synth_v12323.yaml
SETS_V32="datasets/synth_v32_body datasets/synth_v32_wrist"
OUTD=docs/results/data/p9b_v33; mkdir -p "$OUTD"
log "start $STAGE (scenes $SCENES, epochs $EPOCHS)"
# 1. plan the far-cone body scenes (seed 33; split by scene 14/3/3 like every set)
if want plan; then
  [ -d $FAR/worlds ] || run_sim python3 vision/generate_dataset.py plan --out $FAR --scenes "$SCENES" --views 12 --seed 33 --profile v3-body-far \
    || { log "plan FAILED"; exit 1; }
fi
# 2. render (skips scenes already in rendered.txt), finalize, training yaml = v3.2 mix + v3.3 far
if want render; then
  log "render $FAR"; run_sim python3 vision/generate_dataset.py render --out $FAR --labels v3.1; rc=$?
  [ $rc -eq 2 ] && { log "render $FAR ABORTED"; exit 2; }
  run_sim python3 vision/generate_dataset.py finalize --out $FAR
  cat > $YAML <<'Y'
# Phase 9b v3.3: v1 + v2 (7 old classes) + v3.2 body / wrist (coloured mini cones) + v3.3 far body scenes. Test splits evaluated separately.
path: /home/ubuntu/gurdy2/datasets
train: [synth_v1/images/train, synth_v2/images/train, synth_v32_body/images/train, synth_v32_wrist/images/train, synth_v33_far/images/train]
val: [synth_v1/images/val, synth_v2/images/val, synth_v32_body/images/val, synth_v32_wrist/images/val, synth_v33_far/images/val]
names: {0: box, 1: barrel, 2: fire_extinguisher, 3: traffic_cone, 4: toolbox, 5: mannequin, 6: chair, 7: small_box, 8: mini_toolbox, 9: can, 10: mini_cone, 11: mini_extinguisher}
Y
fi
# 3. fine-tune det_v32_s for EPOCHS fixed epochs (never a time budget: a resumed time-budgeted run stops after 1 epoch)
epochs_done() { if [ -f "$RUN/results.csv" ]; then tr -d '\0' < "$RUN/results.csv" | tail -n +2 | awk 'NF {n++} END {print n + 0}'; else echo 0; fi; }
if want train; then
  if [ ! -f models/detector/$NAME.onnx ]; then
    [ -f $YAML ] || { log "train: no $YAML (render first)"; exit 1; }
    if [ -f "$RUN/weights/last.pt" ] && [ "$(epochs_done)" -lt "$EPOCHS" ]; then
      log "train: RESUME $NAME from $(epochs_done) / $EPOCHS epochs"
      run_vis python3 vision/resume_train.py --last "$RUN/weights/last.pt" --workers "$TRAIN_WORKERS"
    elif [ ! -f "$RUN/weights/last.pt" ]; then
      log "train $NAME: $EPOCHS epochs from $BASE"
      run_vis python3 vision/train.py --data-yaml $YAML --name $NAME --model "$BASE" --epochs "$EPOCHS" --patience 40 --workers "$TRAIN_WORKERS"
    fi
    [ -f models/detector/$NAME.onnx ] || run_vis python3 vision/train.py --data-yaml $YAML --name $NAME --model "$BASE" --epochs "$EPOCHS" \
      --patience 40 --export-only
  fi
  [ -f models/detector/$NAME.onnx ] || { log "train: no $NAME.onnx"; exit 1; }
  tr -d '\0' < "$RUN/results.csv" > "$OUTD/${NAME}_results.csv" 2>/dev/null
fi
# 4. eval: regression sets + v3 + v3.2 (coloured) + v3.3 far for det_v33_s; det_v32_s on the far set; mini-cone recall jsons
if want eval; then
  [ -f models/detector/$NAME.onnx ] || { log "eval: no $NAME.onnx"; exit 1; }
  for d in synth_v1 synth_v2 synth_v3_body synth_v3_wrist synth_v32_body synth_v32_wrist synth_v33_far; do
    f=docs/results/phase9b_v33_eval_$d.md
    [ -f $f ] || run_vis python3 vision/eval_detector.py --model models/detector/$NAME.onnx --data datasets/$d --classes v3 --out $f
  done
  f=docs/results/phase9b_v32_eval_synth_v33_far.md
  [ -f $f ] || run_vis python3 vision/eval_detector.py --model models/detector/$OLDM.onnx --data $FAR --classes v3 --out $f
  for m in $NAME $OLDM; do
    [ -f docs/results/phase9b_recall_by_distance_${m}_far.md ] || run_vis python3 vision/recall_by_distance.py --model models/detector/$m.onnx \
      --data datasets/synth_v3_body $SETS_V32 $FAR --out docs/results/phase9b_recall_by_distance_${m}_far.md
    [ -f $OUTD/far_$m.json ] || run_vis python3 vision/recall_by_distance.py --model models/detector/$m.onnx --only mini_cone \
      --data $FAR --json $OUTD/far_$m.json --out $OUTD/cone_far_$m.md
    [ -f $OUTD/coloured_$m.json ] || run_vis python3 vision/recall_by_distance.py --model models/detector/$m.onnx --only mini_cone \
      --data $SETS_V32 --json $OUTD/coloured_$m.json --out $OUTD/cone_coloured_$m.md
  done
fi
# 5. side by side + acceptance verdict (json)
if want report; then
  [ -f docs/results/phase9b_v33_eval_synth_v1.md ] || { log "report: no v3.3 eval"; exit 1; }
  python3 scripts/p9b_report.py --model $OLDM:docs/results/phase9b_v32_eval --model $NAME:docs/results/phase9b_v33_eval \
    --baseline docs/results/phase9b_eval --out docs/results/phase9b_v32_vs_v33.md --json $OUTD/verdict.json
fi
# 6. switch only if acceptance + far gain + no coloured regression (APPLY=1 edits detector_node.py)
if want decide; then
  python3 scripts/p9b_v33_decide.py --verdict $OUTD/verdict.json --far-new $OUTD/far_$NAME.json --far-old $OUTD/far_$OLDM.json \
    --col-new $OUTD/coloured_$NAME.json --col-old $OUTD/coloured_$OLDM.json --out $OUTD/decision.json $([ "${APPLY:-0}" = 1 ] && echo --apply)
fi
log "DONE $STAGE"
}
main "$@"; exit $?
