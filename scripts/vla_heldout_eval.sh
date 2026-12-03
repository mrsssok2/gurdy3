#!/usr/bin/env bash
# VLA held-out grasp eval (docs/results/vla_eval.md; rule: docs/results/vla_plan.md, fixed before any data). Both controllers on the
# committed held-out suite, same commit, 2 runs each, order pipeline r1, vla r1, pipeline r2, vla r2; fresh Gazebo stack per
# controller-run (scripts/grasp_test.sh); the VLA policy in its own container (scripts/vla_server.py, gurdy3/vla:cuda).
#   scripts/vla_heldout_eval.sh SUITE.yaml EXPECTED_SHA256 CHECK_VERDICT_JSON
# Refuses: modified tracked files, a suite sha256 other than EXPECTED, a suite the loader rejects, an inference check that did not
# PASS (rule 4 must pass before any VLA eval). Records RUN/frozen.json (commit, suite sha, checkpoint sha, rules) BEFORE the quiet
# gate and re-checks commit + sha after it. Holds the GPU lock for the whole batch. RUN = brain/runs/vla_heldout/vla_grasp_v1_<ts>;
# RUN/brief.txt = totals + rule verdicts only (the one file the assistant reads); RUN/report.md = per case (for the user).
# Body in main() (INC-20261129-12). Do not edit while it runs.
main() {
set -uo pipefail
cd "$(dirname "$0")/.."
local SUITE=${1:?suite} SHA=${2:?expected sha256} CHECK=${3:?check verdict json}
local CK=models/vla/vla_v1/runs/vla_v1/checkpoints/last/pretrained_model IMG=gurdy3/vla:cuda SRV=gurdy3_vla_server
local TS; TS=$(date -u +%Y%m%d_%H%M%S)
local RUNS=${RUNS:-"1 2"} CTRLS=${CTRLS:-"pipeline vla"} EVAL_NAME=${EVAL_NAME:-vla_grasp_v1}   # smoke: RUNS=1 CTRLS=vla
local RUN=brain/runs/vla_heldout/${EVAL_NAME}_$TS
local PY=${PY:-$HOME/projects/.venv-gurdy3/bin/python}             # host venv: numpy + PIL for the suite check
log() { echo "$(date -u '+%F %T') UTC $*" | tee -a "$RUN/run.log"; }
mkdir -p "$RUN"
[ -z "$(git status --porcelain --untracked-files=no)" ] || { log "REFUSED: modified tracked files"; return 1; }
[ "$(sha256sum "$SUITE" | cut -d' ' -f1)" = "$SHA" ] || { log "REFUSED: suite sha256 mismatch"; return 1; }
PYTHONPATH=gurdy_core "$PY" -m brain.eval.vla_grasp_suite "$SUITE" > "$RUN/suite_check.txt" 2>&1 || { log "REFUSED: suite check failed"; return 1; }
local N; N=$(sed -n 's/^OK (\([0-9]*\) cases)$/\1/p' "$RUN/suite_check.txt")
# INFO_ONLY=1 (user decision 2026-12-03, after the rule-4 FAIL): runs with a FAILED check as information only; the FAIL verdict
# stands, the pipeline stays, and brief / report / frozen.json say so at the top. Default: a check that did not PASS is refused.
if [ "${INFO_ONLY:-0}" = 1 ]; then
  [ -f "$CHECK" ] || { log "REFUSED: no check verdict ($CHECK)"; return 1; }
  log "INFO ONLY: the rule-4 verdict ($CHECK) stands; this run changes no decision"
else
  python3 -c "import json,sys; sys.exit(0 if json.load(open('$CHECK')).get('pass') else 1)" 2>/dev/null \
    || { log "REFUSED: the VLA inference check did not PASS ($CHECK)"; return 1; }
fi
[ -f "$CK/model.safetensors" ] || { log "REFUSED: no checkpoint $CK"; return 1; }
docker image inspect "$IMG" >/dev/null 2>&1 || { log "REFUSED: image $IMG missing"; return 1; }
local COMMIT; COMMIT=$(git rev-parse HEAD)
python3 - "$RUN/frozen.json" "$COMMIT" "$SUITE" "$SHA" "$N" "$CK" "$CHECK" "${INFO_ONLY:-0}" <<'PY'
import hashlib, json, sys
out, commit, suite, sha, n, ck, check, info = sys.argv[1:]
h = hashlib.sha256(open(f"{ck}/model.safetensors", "rb").read()).hexdigest()
json.dump({"commit": commit, "suite": suite, "suite_sha256": sha, "n_cases": int(n), "checkpoint": ck, "checkpoint_sha256": h,
           "camera_map": "body -> camera1, wrist -> camera2 (gurdy_core.vla_export.CAMERA_MAP)", "dtype": "bf16",
           "runs": 2, "order": ["pipeline r1", "vla r1", "pipeline r2", "vla r2"], "check_verdict": check, "info_only": info == "1",
           "scorer": "gurdy_core.vla_eval.window_outcome (fixed 2026-12-03 before the run)",
           "rule": "docs/results/vla_plan.md 'Pre-registered decision rule'"}, open(out, "w"), indent=1)
PY
log "frozen: commit ${COMMIT:0:7}, suite sha ${SHA:0:8}, $N cases"
source scripts/lib_wait_quiet.sh; source scripts/lib_yield.sh
yield_wait log; wait_quiet log
source scripts/gpu_lock.sh && gpu_lock_acquire "gurdy3:vla_heldout_eval" || { log "no lock"; return 1; }
[ "$(git rev-parse HEAD)" = "$COMMIT" ] && [ -z "$(git status --porcelain --untracked-files=no)" ] \
  && [ "$(sha256sum "$SUITE" | cut -d' ' -f1)" = "$SHA" ] || { log "REFUSED after the gate: commit / tree / suite changed"; return 1; }
local r c name
for r in $RUNS; do
  for c in $CTRLS; do
    name=${EVAL_NAME}_${TS}_${c}_r$r
    if [ "$c" = vla ]; then
      docker run -d --rm --gpus all --name "$SRV" -p 127.0.0.1:18777:18777 -v "$PWD:/w:ro" -v "$PWD/models/vla:/models:ro" \
        -v "$HOME/hf_cache:/hf" "$IMG" python3 /w/scripts/vla_server.py \
        --checkpoint "/models/vla_v1/runs/vla_v1/checkpoints/last/pretrained_model" > "$RUN/server_$r.id" 2>> "$RUN/run.log" \
        || { log "vla server did not start"; continue; }
      local i ok=0
      for i in $(seq 1 120); do curl -sf -m 3 http://127.0.0.1:18777/health > "$RUN/server_health_$r.json" 2>/dev/null && { ok=1; break; }; sleep 5; done
      [ $ok = 1 ] || { log "vla server not healthy after 600 s"; docker logs "$SRV" > "$RUN/server_$r.log" 2>&1; docker rm -f "$SRV" >/dev/null 2>&1; continue; }
    fi
    log "$c run $r: start ($name)"
    ALLOW_CONTAINER=$SRV GRASP_SUMMARY="$RUN/grasp_summary.txt" GRASP_TIMEOUT=10800 scripts/grasp_test.sh "$name" -- \
      --suite "$SUITE" --controller "$c" --run-label "$r" > "$RUN/${c}_r$r.out" 2>&1
    log "$c run $r: rc=$?"
    mkdir -p "$RUN/${c}_r$r" && cp docs/results/data/grasp_test/$name/tries.jsonl "$RUN/${c}_r$r/" 2>/dev/null \
      || log "$c run $r: no tries.jsonl"
    if [ "$c" = vla ]; then
      docker logs "$SRV" > "$RUN/server_$r.log" 2>&1
      docker rm -f "$SRV" >/dev/null 2>&1
    fi
  done
done
"$PY" scripts/vla_heldout_report.py "$RUN" "$N" "$CHECK" $([ "${INFO_ONLY:-0}" = 1 ] && echo --info-only) > /dev/null 2>> "$RUN/run.log"
log "done: $RUN/brief.txt"
echo "$RUN" > "$RUN/../last_${EVAL_NAME}.txt"
}
[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }
