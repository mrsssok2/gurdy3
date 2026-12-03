#!/usr/bin/env bash
# Faster gait v1 training on a Vast CPU box (docs/results/speed_gait_v1_plan.md; prerequisite 5). Same flow as the other packs:
#   laptop: pack            -> ~/vast_upload/gait_v1/gait_v1_upload.tar + .sha256 (code = this branch, the terrain_dr2 15M start
#                              checkpoint + vecnormalize + config, manifest)
#   box:    box WORK_DIR    -> 1) preflight (manifest, nproc >= 12, RAM >= 16 GB, disk >= 20 GB, venv with the rl image's exact pins,
#                              the speed tests) 2) probe: PROBE_STEPS of the real config in a throw-away run -> samples/s -> projected
#                              hours + cost (PRICE_PER_H) -> STOP y/N 3) train TOTAL (config: 40M, checkpoints every 5M)
#                              4) gait_v1_results.tar + sha256
#   laptop: unpack RESULTS.tar SHA -> rl/runs/speed_v1/ (git-ignored) + docs/results/data/gait_v1/ (logs)
# Then, on the laptop (CPU): validation runs per 5M checkpoint (rl/tools/speed_v1.py run --split validation), `select` (rule 1), the
# ONE checkpoint + the baseline on the held-out suite, `score`. Nothing is adopted automatically (plan rule 4).
# PPO keeps the config's 10 workers x 4 envs (more cores would change the batch = other hyper-parameters): the box needs >= 12 vCPUs;
# extra cores do not speed it up, single-core speed does.
# Env: PROBE_STEPS (800000: longer than the 409600-step critic warm-up, so the probe also times actor updates), PRICE_PER_H,
#      YES=1 (skip STOP), TOTAL (default: the config's 40M).
# Body in main() (INC-20261129-12).

main() {
set -uo pipefail
cd "$(dirname "$0")/.."
local NAME=gait_v1 OUT=${GAIT_OUT:-$HOME/vast_upload/gait_v1}
local START_RUN=${START_RUN:-$HOME/projects/gurdy3/rl/runs/terrain_dr2}
log() { echo "$(date -u +%H:%M:%S) $*"; }
case "${1:-}" in
pack)
  [ -z "$(git status --porcelain --untracked-files=no)" ] || { echo "tracked files modified: commit first (the pack = HEAD)"; return 1; }
  for f in checkpoints/ppo_latest.zip checkpoints/ppo_vecnormalize_latest.pkl config.yaml; do
    [ -f "$START_RUN/$f" ] || { echo "missing $START_RUN/$f"; return 1; }; done
  mkdir -p "$OUT"; rm -f "$OUT"/gait_v1_*
  git archive --format=tar -o "$OUT/gait_v1_code.tar" HEAD || return 1
  tar -cf "$OUT/gait_v1_start.tar" -C "$(dirname "$START_RUN")" terrain_dr2/checkpoints/ppo_latest.zip \
      terrain_dr2/checkpoints/ppo_vecnormalize_latest.pkl terrain_dr2/config.yaml || return 1
  git rev-parse HEAD > "$OUT/gait_v1_commit.txt"
  (cd "$OUT" && sha256sum gait_v1_code.tar gait_v1_start.tar gait_v1_commit.txt > gait_v1_MANIFEST.sha256 \
    && tar -cf gait_v1_upload.tar gait_v1_MANIFEST.sha256 gait_v1_code.tar gait_v1_start.tar gait_v1_commit.txt \
    && rm -f gait_v1_code.tar gait_v1_start.tar && sha256sum gait_v1_upload.tar > gait_v1_upload.tar.sha256) || return 1
  log "pack: $OUT/gait_v1_upload.tar ($(du -h "$OUT/gait_v1_upload.tar" | cut -f1)), sha256 $(cut -d' ' -f1 "$OUT/gait_v1_upload.tar.sha256"), commit $(cut -c1-7 "$OUT/gait_v1_commit.txt")"
  echo "box:  cd /workspace && pip install -q gdown && gdown FILE_ID -O gait_v1_upload.tar && echo \"$(cut -d' ' -f1 "$OUT/gait_v1_upload.tar.sha256")  gait_v1_upload.tar\" | sha256sum -c - && tar -xf gait_v1_upload.tar && sha256sum -c gait_v1_MANIFEST.sha256 && mkdir -p gait && tar -xf gait_v1_code.tar -C gait && mkdir -p gait/rl/runs && tar -xf gait_v1_start.tar -C gait/rl/runs && cd gait && PRICE_PER_H=<PRICE> bash scripts/gait_vast.sh box /workspace"
  ;;
box)
  local WORK=${2:?usage: box WORK_DIR}; local R=$PWD
  log "1) preflight"
  (cd "$WORK" && sha256sum -c gait_v1_MANIFEST.sha256) || { echo "PREFLIGHT FAIL: manifest"; return 1; }
  local np mem; np=$(nproc); mem=$(awk '/MemTotal/{print int($2/1048576)}' /proc/meminfo)
  log "nproc $np, RAM ${mem} GB, $(df -h "$R" | tail -1 | awk '{print $4}') free"
  [ "$np" -ge 12 ] || { echo "PREFLIGHT FAIL: nproc $np < 12 (10 env workers + learner)"; return 1; }
  [ "$mem" -ge 15 ] || { echo "PREFLIGHT FAIL: RAM ${mem} GB < 16"; return 1; }
  [ -f rl/runs/terrain_dr2/checkpoints/ppo_latest.zip ] || { echo "PREFLIGHT FAIL: start checkpoint not unpacked"; return 1; }
  if [ ! -x venv/bin/python ]; then
    python3 -m venv venv || { apt-get update -qq && apt-get install -y -qq python3-venv libgl1 libegl1 >/dev/null && python3 -m venv venv; } || return 1
    venv/bin/pip install -q torch==2.5.1 --index-url https://download.pytorch.org/whl/cpu && \
    venv/bin/pip install -q numpy==1.26.4 pyyaml==6.0.2 scipy==1.14.1 mujoco==3.3.0 gymnasium==1.0.0 stable-baselines3==2.4.1 \
      tensorboard==2.18.0 onnx==1.17.0 onnxruntime==1.20.1 psutil==6.1.0 pytest==8.3.4 || { echo "PREFLIGHT FAIL: pip (the rl image's pins)"; return 1; }
  fi
  export PYTHONPATH=$R/gurdy_core:$R/sim_mujoco:$R/rl MUJOCO_GL=egl
  venv/bin/python -c "import mujoco, torch, stable_baselines3 as s; print('mujoco', mujoco.__version__, 'torch', torch.__version__, 'sb3', s.__version__)" | tee versions.txt
  (cd rl && ../venv/bin/python -m pytest -q -p no:cacheprovider tests/test_speed_train.py tests/test_speed_v1_score.py) > preflight_tests.log 2>&1 \
    || { tail -20 preflight_tests.log; echo "PREFLIGHT FAIL: tests"; return 1; }
  tail -1 preflight_tests.log
  local START=runs/terrain_dr2/checkpoints/ppo_latest.zip PS=${PROBE_STEPS:-800000}
  log "2) probe: $PS steps of configs/speed_v1.yaml (thrown away)"
  rm -rf rl/runs/gait_probe
  local t0 t1; t0=$(date +%s)
  (cd rl && ../venv/bin/python train.py --config configs/speed_v1.yaml --name gait_probe --widen-from "$START" --timesteps "$PS") > probe.log 2>&1 \
    || { tail -30 probe.log; echo "PROBE FAILED"; return 1; }
  t1=$(date +%s)
  venv/bin/python - "$(( t1 - t0 ))" "$PS" "${TOTAL:-40000000}" "${PRICE_PER_H:-}" <<'PY'
import sys
dt, ps, total, price = float(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
h = dt * total / ps / 3600 * 1.05 + 0.2       # + checkpoints / eval overhead, + setup and results
print(f"probe {ps} steps in {dt:.0f} s ({ps / dt:.0f} samples/s incl. start-up) -> {total / 1e6:.0f}M steps ~ {h:.1f} h"
      + (f" ~ ${h * float(price):.2f} at ${float(price):.3f}/h" if price else " (set PRICE_PER_H for the cost)"))
PY
  rm -rf rl/runs/gait_probe
  if [ "${YES:-0}" != 1 ]; then read -r -p "STOP: start the full run? [y/N] " ok; [ "$ok" = y ] || { echo "stopped by user"; return 3; }; fi
  log "3) train"
  local TS=(); [ -n "${TOTAL:-}" ] && TS=(--timesteps "$TOTAL")
  (cd rl && ../venv/bin/python train.py --config configs/speed_v1.yaml --name speed_v1 --widen-from "$START" "${TS[@]}") > train.log 2>&1 \
    || { tail -30 train.log; echo "TRAIN FAILED (partial checkpoints kept in rl/runs/speed_v1)"; }
  log "4) results tar"
  ls rl/runs/speed_v1/checkpoints/ppo_*_steps.zip >/dev/null 2>&1 || { echo "no checkpoint: nothing to return"; return 1; }
  tar -cf gait_v1_results.tar rl/runs/speed_v1 train.log probe.log versions.txt preflight_tests.log || return 1
  sha256sum gait_v1_results.tar | tee gait_v1_results.tar.sha256
  log "DONE on the box. Download gait_v1_results.tar, then on the laptop: scripts/gait_vast.sh unpack gait_v1_results.tar <sha256>"
  ;;
unpack)
  local T=${2:?usage: unpack RESULTS.tar SHA256} SHA=${3:?sha256}
  [ "$(sha256sum "$T" | cut -d' ' -f1)" = "$SHA" ] || { echo "sha256 MISMATCH: not extracting"; return 1; }
  tar -tf "$T" | grep -v -E '^(rl/runs/speed_v1(/|$)|train\.log$|probe\.log$|versions\.txt$|preflight_tests\.log$)' && { echo "unexpected paths: not extracting"; return 1; }
  [ -e rl/runs/speed_v1 ] && { echo "rl/runs/speed_v1 exists: not overwriting"; return 1; }
  mkdir -p docs/results/data/gait_v1
  tar -xf "$T" && mv train.log probe.log versions.txt preflight_tests.log docs/results/data/gait_v1/ && log "unpacked to rl/runs/speed_v1"
  ;;
*) echo "usage: $0 pack | box WORK_DIR | unpack RESULTS.tar SHA256"; return 2 ;;
esac
}
[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }
