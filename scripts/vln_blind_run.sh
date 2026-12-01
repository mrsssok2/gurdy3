#!/usr/bin/env bash
# BLIND VLN Gazebo run (user decisions 2026-11-30, blind v1): the user's suite through scripts/vln_eval.sh with the FROZEN config
#   model gurdy-sft-400 + keyword fallback (VLNPlanner default) + repair_final_pass ON, pass-through OFF,
#   landmarks gt (= "landmark positions from ground truth"; map landmarks = a later blind v2).
#   nohup scripts/vln_blind_run.sh SUITE.yaml [NAME (vln_blind_v1)] > /tmp/vln_blind.out 2>&1 &
#   DRY_RUN=1 QUIET_S=0 scripts/vln_blind_run.sh SUITE.yaml      (no Gazebo: checks + frozen.json + the command it would run)
# CONFIG=v2 (user decisions 2026-12-01, blind v2): the v1 config + VLN fixes 1-5 ON for this run (VLN_FIXES="stop_goal
#   vocab_phrases via_first strict_handoff avoid_by_code"; route_final = 5b OFF) + CODES_FROM_VERDICTS=1 (refusal codes of every
#   agent layer scored), all recorded in frozen.json; code defaults stay off. Default name vln_blind_v2. CONFIG=v1 (default) = unchanged.
#   CONFIG=v2 nohup scripts/vln_blind_run.sh SUITE.yaml vln_blind_v2 > /tmp/vln_blind_v2.out 2>&1 &
# The assistant NEVER opens the suite: this script only passes its path on (vln_eval.sh reads it) and records its sha256.
# Before the start: refuses when tracked files are modified; records commit + flags + suite sha256 in RUN/frozen.json; waits for
# the quiet gate (GPU lock free AND load1 < 8 for 5 min, scripts/lib_wait_quiet.sh); after the gate re-checks that HEAD and the
# tracked tree did not change (else aborts: the recorded commit must be the code that runs).
# Output (RUN = brain/runs/vln_blind/NAME_<ts>, git-ignored, NOT committed by this script):
#   RUN/launcher.log  gate + start / end only (no episode ids)          RUN/brief.txt  totals + failure codes only (for the assistant)
#   RUN/eval/report.md  the FULL per-episode report (for the user)     RUN/eval.out   vln_eval.sh output (per-episode; for the user)
# Body in main() (INC-20261129-12). Do not edit while it runs.
main() {
set -uo pipefail
cd "$(dirname "$0")/.."
CONFIG=${CONFIG:-v1}
case "$CONFIG" in v1|v2) ;; *) echo "unknown CONFIG '$CONFIG' (v1 | v2)"; return 2 ;; esac
SUITE=${1:?usage: [CONFIG=v1|v2] scripts/vln_blind_run.sh SUITE.yaml [NAME]}; NAME=${2:-vln_blind_$CONFIG}
V2_FIXES="stop_goal vocab_phrases via_first strict_handoff avoid_by_code"
VLN_EVAL=${VLN_EVAL:-scripts/vln_eval.sh}; PY=${PY:-python3}
[ -f "$SUITE" ] || { echo "no suite file: $SUITE"; return 2; }
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then echo "refusing: tracked files are modified (commit first; the run must be one commit)"; return 2; fi
COMMIT=$(git rev-parse HEAD); SHA=$(sha256sum "$SUITE" | cut -d' ' -f1)
RUN=${RUN_DIR:-brain/runs/vln_blind/${NAME}_$(date -u +%Y%m%d_%H%M%S)}; mkdir -p "$RUN"; LOG=$RUN/launcher.log
log() { echo "$(date -u +%T) $*" | tee -a "$LOG"; }
cat > "$RUN/frozen.json" <<JSON
{"name": "$NAME", "recorded": "$(date -u +%FT%TZ)", "commit": "$COMMIT", "suite": "$SUITE", "suite_sha256": "$SHA",
 "model": "gurdy-sft-400", "keyword_fallback": true, "repair_final_pass": 1, "pass_through": 0, "landmarks": "gt",
 "landmarks_label": "landmark positions from ground truth"}
JSON
if [ "$CONFIG" = v2 ]; then     # the v2 keys are added to the SAME object (v1 frozen.json stays exactly as before)
  $PY - "$RUN/frozen.json" "$V2_FIXES" <<'PYV2' || { echo "cannot record the v2 config"; return 2; }
import json, sys
p, fixes = sys.argv[1], sys.argv[2].split()
d = json.load(open(p))
d.update({"config": "v2", "vln_fixes": fixes, "route_final": False, "codes_from_verdicts": True})
open(p, "w").write(json.dumps(d) + "\n")
PYV2
fi
log "$NAME: frozen config recorded before start (commit $COMMIT, suite sha256 ${SHA:0:12}); gate: lock free + load1 < ${LOAD_MAX:-8} for ${QUIET_S:-300} s"
source scripts/lib_wait_quiet.sh
wait_quiet log
if [ "$(git rev-parse HEAD)" != "$COMMIT" ] || [ -n "$(git status --porcelain --untracked-files=no)" ] || [ "$(sha256sum "$SUITE" | cut -d' ' -f1)" != "$SHA" ]; then
  log "ABORT: HEAD, the tracked tree or the suite changed while waiting (recorded $COMMIT)"; echo "ABORTED changed_while_waiting" > "$RUN/status.txt"; return 3
fi
CMD=(env MODEL=gurdy-sft-400 REPAIR_FINAL_PASS=1 PASS_THROUGH=0 LANDMARKS=gt RUN_DIR="$RUN/eval" "$VLN_EVAL" "$SUITE")
[ "$CONFIG" = v2 ] && CMD=(env MODEL=gurdy-sft-400 REPAIR_FINAL_PASS=1 PASS_THROUGH=0 LANDMARKS=gt "VLN_FIXES=$V2_FIXES" CODES_FROM_VERDICTS=1
                           RUN_DIR="$RUN/eval" "$VLN_EVAL" "$SUITE")
if [ "${DRY_RUN:-0}" = 1 ]; then log "would run: ${CMD[*]}"; return 0; fi
log "start"; t0=$(date +%s)
"${CMD[@]}" > "$RUN/eval.out" 2>&1; rc=$?
log "vln_eval.sh rc=$rc after $(( ($(date +%s) - t0) / 60 )) min"
$PY -m brain.vln.blind_brief "$RUN/eval" --frozen "$RUN/frozen.json" > "$RUN/brief.txt" 2>> "$LOG" || log "brief FAILED"
log "brief: $RUN/brief.txt; full per-episode report (for the user): $RUN/eval/report.md"
return $rc
}
main "$@"; exit $?
