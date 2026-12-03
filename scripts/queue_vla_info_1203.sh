#!/usr/bin/env bash
# VLA held-out grasp eval as INFORMATION ONLY (user decision 2026-12-03 after the rule-4 FAIL; docs/results/vla_eval.md top note):
#   1) dev smoke of the VLA path (vla_smoke_dev.yaml, vla only)         hard limit 60 min   -> on failure: STOP (suite stays unspent)
#   2) held-out vla_grasp_v1, both controllers x 2 runs                 hard limit 6 h      -> the suite is spent
# Both with INFO_ONLY=1 and the FAILED check verdict; each step yields + waits for quiet + holds the GPU lock (vla_heldout_eval.sh).
# A step at its limit gets SIGINT, SIGKILL 120 s later, then this chain's containers are removed by exact name.
#   nohup scripts/queue_vla_info_1203.sh > docs/results/data/queue_vla_1203/queue_info.out 2>&1 &
# Body in main() (INC-20261129-12). Do not edit while it runs.
SUITE=brain/eval/blind/vla_grasp_v1.yaml
SUITE_SHA=ec2bcbf1a67b243b582f9b841e8500ed9a9b0de4b9f5fa6e5c52a30db816ec80
CHECK=docs/results/data/vla_infer_check/20261203_125608/verdict.json
main() {
set -uo pipefail
cd "$(dirname "$0")/.."
local D=docs/results/data/queue_vla_1203
mkdir -p "$D"
log() { echo "$(date -u '+%F %T') UTC $*" | tee -a "$D/queue_info.log"; }
step() {      # step NAME LIMIT_S CMD...
  local name=$1 lim=$2; shift 2
  timeout --signal=INT --kill-after=120 "$lim" "$@"; local rc=$?
  if [ $rc = 124 ] || [ $rc = 137 ]; then
    log "$name: TIME LIMIT ${lim} s hit (rc $rc): removing this chain's containers"
    docker rm -f gurdy3_vla_server gurdy3_grasp >/dev/null 2>&1
  fi
  return $rc; }
log "queue_vla_info_1203 start, commit $(git rev-parse --short HEAD); INFO ONLY (rule-4 FAIL stands, pipeline stays)"
log "1) dev smoke (limit 60 min)"
local SM; SM=$(sha256sum brain/eval/vla_smoke_dev.yaml | cut -d' ' -f1)
step smoke 3600 env INFO_ONLY=1 RUNS=1 CTRLS=vla EVAL_NAME=vla_smoke_dev scripts/vla_heldout_eval.sh brain/eval/vla_smoke_dev.yaml "$SM" "$CHECK" >> "$D/smoke_info.out" 2>&1
log "smoke rc=$?"
local SR; SR=$(cat brain/runs/vla_heldout/last_vla_smoke_dev.txt 2>/dev/null)
if ! "$HOME/projects/.venv-gurdy3/bin/python" -c "
import json, sys
rows = [json.loads(x) for x in open('$SR/vla_r1/tries.jsonl') if x.strip()]
ok = len(rows) == 2 and all(r.get('outcome') != 'error' and r.get('seg_samples', 0) > 0 and (r.get('vla') or {}).get('ticks', 0) >= 50
                            and (r.get('vla') or {}).get('errors', 1) == 0 for r in rows)
print('smoke', 'PASS' if ok else 'FAIL', [(r.get('outcome'), (r.get('vla') or {}).get('ticks'), (r.get('vla') or {}).get('errors'), r.get('detail')) for r in rows])
sys.exit(0 if ok else 1)" >> "$D/queue_info.log" 2>&1; then
  log "smoke FAIL: STOP; held-out eval NOT started (the suite stays unspent)"; return 1
fi
log "2) smoke PASS: held-out eval, INFO ONLY (limit 6 h)"
step heldout 21600 env INFO_ONLY=1 scripts/vla_heldout_eval.sh "$SUITE" "$SUITE_SHA" "$CHECK" >> "$D/eval_info.out" 2>&1
log "eval rc=$?; brief: $(ls -d brain/runs/vla_heldout/vla_grasp_v1_*/ 2>/dev/null | tail -1)brief.txt"
}
[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }
