#!/usr/bin/env bash
# Tonight's VLA chain (user 2026-12-03): (1) wait for the VLA image (scripts/vla_wheelhouse.sh builds it; max 8 h);
# (2) vla_infer_check.sh prepare (CPU dry run; weights into ~/hf_cache; a docker job, so UNDER the GPU lock, retried 3x for the
# network); (3) vla_infer_check.sh run (rule 4; takes the lock itself); (4) ONLY on PASS: scripts/vla_heldout_eval.sh on the
# held-out suite (both controllers x 2 runs, lock for the whole batch); (5) ALWAYS at the end: touch ~/.gurdy/vla_tonight.done
# (the needed-scans r4 queue in the speed worktree waits for it).
#   nohup scripts/queue_vla_1203.sh > docs/results/data/queue_vla_1203/queue.out 2>&1 &
# Body in main() (INC-20261129-12). Do not edit while it runs.
SUITE=brain/eval/blind/vla_grasp_v1.yaml
SUITE_SHA=ec2bcbf1a67b243b582f9b841e8500ed9a9b0de4b9f5fa6e5c52a30db816ec80
main() {
set -uo pipefail
cd "$(dirname "$0")/.."
local D=docs/results/data/queue_vla_1203 M=${VLA_DONE:-$HOME/.gurdy/vla_tonight.done}
mkdir -p "$D" "$(dirname "$M")"
log() { echo "$(date -u '+%F %T') UTC $*" | tee -a "$D/queue.log"; }
trap "touch '$M'; echo 'marker $M written' >> '$D/queue.log'" EXIT     # expanded NOW: the trap runs after main's locals are gone (INC-20261203-14)
trap 'trap - EXIT; log "stopped by a signal: NO marker"; exit 143' TERM INT HUP
log "queue_vla_1203 start, commit $(git rev-parse --short HEAD)"
local t0; t0=$(date +%s)
until docker image inspect gurdy3/vla:cuda >/dev/null 2>&1; do
  [ $(( $(date +%s) - t0 )) -lt 28800 ] || { log "image not built after 8 h: stopping"; return 1; }
  sleep 60
done
log "1) image ready; prepare (CPU dry run, under the lock)"
local i ok=0
for i in 1 2 3; do
  scripts/gpu_lock.sh run gurdy3:vla_prepare -- scripts/vla_infer_check.sh prepare >> "$D/prepare.log" 2>&1 && [ -f /tmp/vla_prep/cpu_dry.json ] && { ok=1; break; }
  log "prepare try $i failed"; sleep 120
done
[ $ok = 1 ] || { log "prepare failed 3x: no check, no eval"; return 1; }
log "2) inference check"
scripts/vla_infer_check.sh run >> "$D/vla_infer_check.out" 2>&1
log "check rc=$?"
local V; V=$(ls -d docs/results/data/vla_infer_check/*/ 2>/dev/null | tail -1)verdict.json
[ -f "$V" ] || { log "no verdict.json: no eval"; return 1; }
if ! python3 -c "import json,sys; sys.exit(0 if json.load(open('$V')).get('pass') else 1)"; then
  log "check FAIL ($V): no VLA eval (rule 4)"; return 0
fi
log "3) check PASS: dev smoke of the VLA path (brain/eval/vla_smoke_dev.yaml, 2 cases, vla only; NOT held-out)"
local SM; SM=$(sha256sum brain/eval/vla_smoke_dev.yaml | cut -d' ' -f1)
RUNS=1 CTRLS=vla EVAL_NAME=vla_smoke_dev scripts/vla_heldout_eval.sh brain/eval/vla_smoke_dev.yaml "$SM" "$V" >> "$D/smoke.out" 2>&1
log "smoke rc=$?"
local SR; SR=$(cat brain/runs/vla_heldout/last_vla_smoke_dev.txt 2>/dev/null)
if ! "$HOME/projects/.venv-gurdy3/bin/python" -c "
import json, sys
rows = [json.loads(x) for x in open('$SR/vla_r1/tries.jsonl') if x.strip()]
ok = len(rows) == 2 and all(r.get('outcome') != 'error' and r.get('seg_samples', 0) > 0 and (r.get('vla') or {}).get('ticks', 0) >= 50
                            and (r.get('vla') or {}).get('errors', 1) == 0 for r in rows)
print('smoke', 'PASS' if ok else 'FAIL', [(r.get('outcome'), (r.get('vla') or {}).get('ticks'), (r.get('vla') or {}).get('errors'), r.get('detail')) for r in rows])
sys.exit(0 if ok else 1)" >> "$D/queue.log" 2>&1; then
  log "smoke FAIL: held-out eval NOT started (the suite stays unspent)"; return 0
fi
log "4) smoke PASS: held-out eval"
scripts/vla_heldout_eval.sh "$SUITE" "$SUITE_SHA" "$V" >> "$D/eval.out" 2>&1
log "eval rc=$?; brief: $(ls -d brain/runs/vla_heldout/vla_grasp_v1_*/ 2>/dev/null | tail -1)brief.txt"
}
[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }
