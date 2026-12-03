#!/usr/bin/env bash
# Rule (user 2026-12-03, INC-20261203-04): gurdy3's GPU Ollama (port 11435) keeps models in VRAM ONLY while a gurdy3 job holds
# ~/projects/.gpu_lock. Every INTERVAL s: if the lock is free or held by another project and /api/ps lists models -> unload each
# with keep_alive 0 (an API call; no process is killed). Loop:  nohup scripts/ollama_lock_guard.sh > ~/.gurdy/ollama_guard.log 2>&1 &
# Once:  scripts/ollama_lock_guard.sh once.  Body in main() (INC-20261129-12).
main() {
local PORT=${OLLAMA_PORT:-11435} INTERVAL=${GUARD_INTERVAL_S:-30} LOCK=${GPU_LOCK:-$HOME/projects/.gpu_lock}
check() {
  local owner models m
  owner=$(sed -n 's/^owner=//p' "$LOCK.info" 2>/dev/null)
  case "$owner" in gurdy3:*) return 0 ;; esac
  models=$(curl -s -m 5 "localhost:$PORT/api/ps" | python3 -c "import json,sys
try: [print(x['name']) for x in json.load(sys.stdin).get('models', [])]
except Exception: pass")
  for m in $models; do
    curl -s -m 30 "localhost:$PORT/api/generate" -d "{\"model\":\"$m\",\"keep_alive\":0}" >/dev/null
    echo "$(date -u '+%F %T') UTC unloaded $m (lock: ${owner:-free})"
  done; }
[ "${1:-}" = once ] && { check; return 0; }
while true; do check; sleep "$INTERVAL"; done
}
[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }
