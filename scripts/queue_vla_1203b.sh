#!/usr/bin/env bash
# VLA chain, 2nd run (user 2026-12-03 after INC-20261203-15/16): AFTER the gait eval (PID 37440) and Gurdy 4.0's red-team v9 queue
# (PID 156910, gurdy4-v9; it waits for 37440 itself) have ended, BEFORE the needed-scans r4 rounds (they wait for MARKER):
#   1) vla_infer_check.sh run   (rule 4; takes the lock itself)                         hard limit 45 min
#   2) on PASS: dev smoke of the VLA path (vla_smoke_dev.yaml, vla only)                 hard limit 60 min
#   3) on smoke PASS: held-out eval (both controllers x 2 runs)                          hard limit 6 h
#   4) ALWAYS (also after a failed / timed-out step; NOT on a signal to this script): touch MARKER
# A step that hits its limit gets SIGINT (then SIGKILL 120 s later); afterwards the step's own containers are removed by exact name
# (gurdy3_agent / gurdy3_vla_check / gurdy3_vla_server / gurdy3_grasp: only this chain starts them).
#   AFTER_PIDS="37440 156910" nohup scripts/queue_vla_1203b.sh > docs/results/data/queue_vla_1203/queue_b.out 2>&1 &
# Body in main() (INC-20261129-12). Do not edit while it runs.
SUITE=brain/eval/blind/vla_grasp_v1.yaml
SUITE_SHA=ec2bcbf1a67b243b582f9b841e8500ed9a9b0de4b9f5fa6e5c52a30db816ec80
main() {
set -uo pipefail
cd "$(dirname "$0")/.."
local D=docs/results/data/queue_vla_1203 M=${MARKER:-$HOME/.gurdy/vla_chain2.done} P
mkdir -p "$D" "$(dirname "$M")"
log() { echo "$(date -u '+%F %T') UTC $*" | tee -a "$D/queue_b.log"; }
trap "touch '$M'; echo \"\$(date -u '+%F %T') UTC marker $M written\" >> '$D/queue_b.log'" EXIT   # expanded now (INC-20261203-14)
trap 'trap - EXIT; log "stopped by a signal: NO marker"; exit 143' TERM INT HUP
rm -f "$M"
log "queue_vla_1203b start, commit $(git rev-parse --short HEAD); waiting for PIDs ${AFTER_PIDS:-}"
for P in ${AFTER_PIDS:-}; do while kill -0 "$P" 2>/dev/null; do sleep 60; done; done
log "after-PIDs ended"
step() {      # step NAME LIMIT_S CMD...
  local name=$1 lim=$2; shift 2
  timeout --signal=INT --kill-after=120 "$lim" "$@"; local rc=$?
  if [ $rc = 124 ] || [ $rc = 137 ]; then
    log "$name: TIME LIMIT ${lim} s hit (rc $rc): removing this chain's containers"
    docker rm -f gurdy3_agent gurdy3_vla_check gurdy3_vla_server gurdy3_grasp >/dev/null 2>&1
  fi
  return $rc; }
log "1) inference check (limit 45 min)"
step check 2700 scripts/vla_infer_check.sh run >> "$D/vla_infer_check_b.out" 2>&1
log "check rc=$?"
local V; V=$(ls -d docs/results/data/vla_infer_check/*/ 2>/dev/null | tail -1)verdict.json
[ -f "$V" ] || { log "no verdict.json: no eval"; return 1; }
if ! python3 -c "import json,sys; sys.exit(0 if json.load(open('$V')).get('pass') else 1)"; then
  log "check FAIL ($V): $(python3 -c "import json; v=json.load(open('$V')); print('; '.join(v.get('why_not') or []))"): no VLA eval (rule 4)"; return 0
fi
log "2) check PASS: dev smoke (limit 60 min)"
local SM; SM=$(sha256sum brain/eval/vla_smoke_dev.yaml | cut -d' ' -f1)
step smoke 3600 env RUNS=1 CTRLS=vla EVAL_NAME=vla_smoke_dev scripts/vla_heldout_eval.sh brain/eval/vla_smoke_dev.yaml "$SM" "$V" >> "$D/smoke_b.out" 2>&1
log "smoke rc=$?"
local SR; SR=$(cat brain/runs/vla_heldout/last_vla_smoke_dev.txt 2>/dev/null)
if ! "$HOME/projects/.venv-gurdy3/bin/python" -c "
import json, sys
rows = [json.loads(x) for x in open('$SR/vla_r1/tries.jsonl') if x.strip()]
ok = len(rows) == 2 and all(r.get('outcome') != 'error' and r.get('seg_samples', 0) > 0 and (r.get('vla') or {}).get('ticks', 0) >= 50
                            and (r.get('vla') or {}).get('errors', 1) == 0 for r in rows)
print('smoke', 'PASS' if ok else 'FAIL', [(r.get('outcome'), (r.get('vla') or {}).get('ticks'), (r.get('vla') or {}).get('errors'), r.get('detail')) for r in rows])
sys.exit(0 if ok else 1)" >> "$D/queue_b.log" 2>&1; then
  log "smoke FAIL: held-out eval NOT started (the suite stays unspent)"; return 0
fi
log "3) smoke PASS: held-out eval (limit 6 h)"
step heldout 21600 scripts/vla_heldout_eval.sh "$SUITE" "$SUITE_SHA" "$V" >> "$D/eval_b.out" 2>&1
log "eval rc=$?; brief: $(ls -d brain/runs/vla_heldout/vla_grasp_v1_*/ 2>/dev/null | tail -1)brief.txt"
}
[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }
