# DRY_RUN=1 stubs for scripts/overnight_1129.sh: no lock, no Docker, no Gazebo, no Ollama; the control flow (block order, retry /
# skip after 3 failed starts, deadline, monitor off, Ollama unload, report) is testable on the CPU (brain/tests/test_overnight_1129.py).
# Knobs: DRY_FAIL="vln:3,vlm:1" (that block fails its first N starts without results), DRY_BLOCK_MIN=30 (each block run advances the
# fake clock by this many minutes), DRY_LEFT_LOADED="moondream" (a model still loaded after the unload).
DRY_STATE=$(mktemp -d); echo 0 > "$DRY_STATE/clock"
docker_count() { echo 0; }
sleep() { :; }
elapsed() { cat "$DRY_STATE/clock"; }
_dry_tick() { echo $(( $(cat "$DRY_STATE/clock") + ${DRY_BLOCK_MIN:-30} * 60 )) > "$DRY_STATE/clock"; }
_dry_fail() {   # _dry_fail NAME -> 0 when this start of NAME must fail
  local want n f="$DRY_STATE/n_$1"
  want=$(tr ',' '\n' <<< "${DRY_FAIL:-}" | sed -n "s/^$1://p"); n=$(( $(cat "$f" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$f"
  [ -n "$want" ] && [ "$n" -le "$want" ]; }
run_fetch() { _dry_tick; _dry_fail fetch && return 1; mkdir -p "$OUT/fetch/fetch"
  for id in $FETCH_IDS; do python3 -c 'import json,sys; i=sys.argv[1]; c=i.rsplit("_",1)[0]
held = "0.17 0.0 0.17 0.0"; robot = "0.0 0.0 0.107 0.0"
print(json.dumps({"id": i, "class": c, "model": "f_dry_" + c, "command": "pick up the " + c, "dist_m": "1.0", "detector": "dry",
                  "status": "ran", "wall_s": 300, "reply": "I picked up the " + c + " in room A and I am holding it with the arm folded.",
                  "can_before": "1.0 0.0 0.0 0.0", "robot_before": robot, "can_after": held, "robot_after": robot,
                  "can_5s": held, "robot_5s": robot, "attempts": [0, 0]}))' "$id"; done > "$OUT/fetch/fetch/tries.jsonl"
  echo "budget=$1" > "$OUT/fetch/budget.txt"; }
run_vln() { _dry_tick; _dry_fail vln && return 1; mkdir -p "$OUT/vln/episodes"
  for e in dev_kitchen_chair_barrel dev_kitchen_avoid_office dev_unknown_sofa; do echo "{\"episode\": \"$e\", \"status\": \"ok\"}" > "$OUT/vln/episodes/$e.json"; done
  echo '{"episodes": 3, "success_rate": 0.667}' > "$OUT/vln/summary.json"; echo "# VLN dry report" > "$OUT/vln/report.md"; }
run_vlm() { _dry_tick; _dry_fail vlm && return 1; mkdir -p "$OUT/vlm"
  echo '{"models": {"moondream": {"hallucination_rate": 0.1}}}' > "$OUT/vlm/summary.json"; echo "# VLM dry report" > "$OUT/vlm/report.md"; }
ollama_unload_all() { echo "${DRY_LEFT_LOADED:-}"; }
