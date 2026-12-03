#!/usr/bin/env bash
# Faster gait v1 evaluation (docs/results/speed_gait_v1_plan.md adoption rule, fixed before training), behind tonight's VLA chain:
#   waits for ~/.gurdy/vla_tonight.done; yield + quiet gate; ONE GPU lock for the whole batch (CPU MuJoCo in gurdy2/rl:cpu);
#   1) rule 1: validation seeds 0-99 for every 5M checkpoint (rule-1 cells only + the 144-start gate at the new limits), `select`
#      -> exactly ONE checkpoint;  2) held-out speed_v1 (seeds 10000-10019, all parts) on that checkpoint AND the baseline
#      terrain_dr2 15M (ppo_latest), same runner;  3) `score` C1-C9 -> verdict.json + brief.txt. C10 (Gazebo) runs only after
#      C1-C9 pass and is NOT built yet (needs the ONNX export + the policy runtime with the 2 load inputs + the new Nav2 limits).
# Refuses modified tracked files; records commit + suite sha256 before the gate. Out: docs/results/data/gait_v1_eval/<ts>/.
#   nohup scripts/queue_gait_eval.sh > /tmp/queue_gait_eval.out 2>&1 &
# Body in main() (INC-20261129-12). Do not edit while it runs.
main() {
set -uo pipefail
cd "$(dirname "$0")/.."
local M=${VLA_DONE:-$HOME/.gurdy/vla_tonight.done} TS; TS=$(date -u +%Y%m%d_%H%M%S)
local O=docs/results/data/gait_v1_eval/$TS LIB=$HOME/projects/gurdy3/scripts
mkdir -p "$O"
log() { echo "$(date -u '+%F %T') UTC $*" | tee -a "$O/run.log"; }
[ -z "$(git status --porcelain --untracked-files=no)" ] || { log "REFUSED: modified tracked files"; return 1; }
local COMMIT SHA; COMMIT=$(git rev-parse HEAD); SHA=$(sha256sum rl/heldout/speed_v1.yaml | cut -d' ' -f1)
printf '{"commit": "%s", "suite_sha256": "%s", "baseline": "terrain_dr2:latest", "candidate_run": "speed_v1"}\n' "$COMMIT" "$SHA" > "$O/frozen.json"
log "waiting for $M (VLA chain)"
until [ -e "$M" ]; do sleep 60; done
source "$LIB/lib_wait_quiet.sh"; source "$LIB/lib_yield.sh"
yield_wait log; wait_quiet log
source "$LIB/gpu_lock.sh" && gpu_lock_acquire "gurdy3:gait_v1_eval" || { log "no lock"; return 1; }
[ "$(git rev-parse HEAD)" = "$COMMIT" ] && [ "$(sha256sum rl/heldout/speed_v1.yaml | cut -d' ' -f1)" = "$SHA" ] \
  || { log "REFUSED after the gate: commit / suite changed"; return 1; }
R() { docker run --rm --cpus 10 -v "$PWD:/w" -e PYTHONPATH=/w/gurdy_core:/w/sim_mujoco:/w:/w/rl -w /w/rl --entrypoint python3 gurdy2/rl:cpu "$@"; }
log "0) tests"
R -m pytest -q -p no:cacheprovider tests/test_speed_v1_runner.py tests/test_speed_v1_score.py tests/test_speed_train.py > "$O/tests.log" 2>&1 \
  || { log "tests FAILED: stopping"; return 1; }
log "1) validation (rule 1)"
local s files=()
for s in 5000000 10000000 15000000 20000000 25000000 30000000 35000000 40000000; do
  R tools/speed_v1.py run --policy "speed_v1:$s" --split validation --n-seeds 100 --parts command start --selection-only --workers 10 \
    --out "/w/$O/val_$s.json" >> "$O/val.log" 2>&1 && files+=("/w/$O/val_$s.json") || log "validation $s FAILED"
done
R tools/speed_v1.py select "${files[@]}" > "$O/select.txt" 2>&1
local SEL; SEL=$(sed -n 's/^SELECTED: //p' "$O/select.txt")
log "selected: ${SEL:-none}"
[ -n "$SEL" ] && [ "$SEL" != None ] || { log "no checkpoint passes the start gate: terrain_dr2 stays (rule 1)"; echo "FAIL rule 1: no candidate passed the 144-start gate" > "$O/brief.txt"; return 0; }
log "2) held-out: $SEL + baseline"
R tools/speed_v1.py run --policy "$SEL" --split heldout --workers 10 --out "/w/$O/heldout_cand.json" >> "$O/heldout.log" 2>&1 || { log "held-out candidate FAILED"; return 1; }
R tools/speed_v1.py run --policy terrain_dr2:latest --split heldout --workers 10 --out "/w/$O/heldout_base.json" >> "$O/heldout.log" 2>&1 || { log "held-out baseline FAILED"; return 1; }
log "3) score"
R tools/speed_v1.py score --cand "/w/$O/heldout_cand.json" --base "/w/$O/heldout_base.json" --out "/w/$O/verdict.json" > "$O/score.txt" 2>&1
{ echo "selected (rule 1): $SEL"; cat "$O/score.txt"
  echo "C10 (Gazebo): $(grep -q '^PASS' "$O/score.txt" && echo 'due (C1-C9 passed); not built yet' || echo 'not run (C1-C9 did not all pass)')"; } > "$O/brief.txt"
log "done: $(head -2 "$O/brief.txt" | tail -1)"
}
[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }
