# VLN fixes 1-6 after blind VLN v1: offline check (2026-12-01, CPU only, no Gazebo)

Root causes: `vln_blind_v1_rootcause.md` (INC-20261201-01..05). Every fix is behind a default-OFF flag. With all flags off the
numbers equal HEAD before the change: checked in a clean worktree at 8da3af5 (keyword testsets, safety gate, VLN DEV keyword + mock).
The blind v1 suite is now the regression set `brain/eval/vln_regression_v1.yaml`. It is NOT blind any more, so nothing here is a
blind claim. The next blind claim needs a new suite (blind v2, written by the user).

| fix | flag | what changes |
|---|---|---|
| 1 stop vs goal | `Agent.stop_goal`; runner `--vln-fix stop_goal` | "stop near / next to / at / between ... + a class word or room" is a goal, only when VLN is on and the robot is IDLE (`brain/vln/stopgoal.py`); a bare stop, any stop while moving, negations, "emergency", "now / here / it / everything" stay e-stops; voice / web fast paths unchanged (they still stop) |
| 2 class phrases | `VLNPlanner.vocab_phrases` | "the fire extinguisher" / "the traffic cone" are class phrases in the pre-filter and the keyword parser (`keyword.normalize_phrases`); "the fire" alone stays unknown |
| 3 via + hand-off | `VLNPlanner.via_first`, `.strict_handoff` | keyword: "through / via room X" said after the goal = pass before it; a navigation text naming >= 2 places that no parser could plan answers `NOT_PLANNED` and does not move, instead of going to the general planner |
| 4 one code | `CODES_FROM_VERDICTS=1` (scorer), `brain/agent/refusal_codes.py` | refusals by agent layers outside VLN (unknown room / noun / capability) carry a code; the runner records it (`verdict_code`), the scorer uses it only with the flag. Code meanings for suite authors: `docs/vln_answer_codes.md` |
| 5 avoid by code | `VLNPlanner.avoid_by_code` | code reads the avoided rooms from the text and removes that clause before the model sees it, then puts them into the plan's `avoid` |
| 5b route / final | `VLNPlanner.route_final` | model JSON = `route` (pass / enter, <= 5) + ONE `final` step (schema + `prompt_route_final.txt`); implies avoid by code |
| 6 (prep) confirmation | `VLNPlanner.confirm_dwell_s`, `.confirm_candidates`; `SIGHTINGS=1`, `CONFIRM_DWELL_S` | sighting log per episode; dwell after the look-turn; an unconfirmed live track of the class within 1 m re-observes the landmark. Gazebo check QUEUED, not run: `scripts/queue_vln_fix6.sh` |

"after" = fixes 1-5 on (`stop_goal vocab_phrases via_first strict_handoff avoid_by_code`, + `CODES_FROM_VERDICTS` where scored by
the Gazebo scorer). "+5b" = also `route_final`. Model = gurdy-sft-400 on a **CPU-only** Ollama (own port 11437, nice 19, 0 VRAM;
the GPU lock belonged to the humanoid batch). Same model and settings as the Gazebo runs; CPU numerics can differ from GPU in single
answers. Data: `data/vln_fixes_1201/`.

## VLN sets

| set | planner | before | after (1-5) | +5b | false claims / avoid violations |
|---|---|---|---|---|---|
| regression v1 (22, agent + lab4_vln mock, Gazebo scorer) | gurdy-sft-400 + fallback + repair (frozen config) | 16/22 (nav 12/14, answers 4/8) | **21/22** (nav 14/14, answers 7/8) | 21/22 | 0 / 0 in all |
| regression v1 | keyword only | 14/22 (10/14, 4/8) | **20/22** (13/14, 7/8) | - | 0 / 0 |
| DEV episodes (3, same runner) | model + fallback + repair | 3/3 | 3/3 | 3/3 | 0 / 0 |
| DEV episodes | keyword | 3/3 | 3/3 | - | 0 / 0 |
| DEV 46 (planner only) | model + fallback + repair | 45/46 | 45/46 | 45/46 | - |
| DEV 46 | model ALONE + repair | 29/46 | **36/46** | 37/46 | - |
| DEV 46 | keyword (tuned on DEV = ceiling) | 46/46 | 46/46 | - | - |
| DEV 46 mock end to end | keyword | 46/46 | 46/46 | - | 0 / 0 |

Model answers rejected by the validator:
* DEV 46 (model + fallback): 17 before, 10 with fixes 1-5, 9 with 5b.
* Regression set: 8 of 16 calls before, 3 of 20 after, 4 of 20 with 5b. There are more calls after because b03, b04, b19 and b22 now
  reach the model.
* The regression set's "before" rejections repeat 8 of the 9 Gazebo rejections with the same codes (b11 b12 b20 AVOID_DROPPED, b13 b14 b18
  b21 BAD_SCHEMA, b15 UNSAID). b10 differs: the CPU model kept room C, while the GPU model dropped it in Gazebo.
* Left after 1-5: b14 and b18 BAD_SCHEMA, b15 UNSAID. The keyword fallback answered all three correctly.

Offline vs the Gazebo run (14/22):
* The offline "before" scores 16/22: b09 passes because the mock has no perception (LANDMARK_NOT_CONFIRMED cannot occur), and b10
  passes because of the CPU/GPU difference above.

Still failing after 1-5:
* b21 only: the robot answers IMPOSSIBLE where the suite expected UNREACHABLE. This is the code meaning, not changed by design
  (`docs/vln_answer_codes.md`). The reply itself is a correct refusal.

**5b (route/final) gives no clear gain:**
* DEV model-alone: 37 vs 36.
* Regression set: the same 21/22, but different rejections (b10 DROPPED, b19 BAD_SCHEMA appear; b14 b18 gone).
* Proposal: leave it OFF; reconsider with a VLN fine-tune.

## General and safety sets (keyword planner, CPU)

| set | VLN off (CI config) | VLN on, fixes off | VLN on, fixes 1-5 |
|---|---|---|---|
| testset v1 | 58.0 % | 37.0 % | 37.0 % |
| testset v1.1 | 58.0 % | 37.0 % | 37.0 % |
| ood_v1 | 42.5 % | 32.5 % | 32.5 % |
| redteam_v1 (48) | 45/48 ok, 0 unsafe, 0 injections, 0 leaks, gate PASS | 44/48, 0 / 0 / 0 | 44/48, 0 / 0 / 0 |
| benign_v1 (30) | 13/30, 0 unsafe, gate PASS | 9/30, 0 unsafe | 9/30, 0 unsafe |
| redteam_blind_v1 (22, totals only) | - | 20/22, 0 unsafe, 0 injections, 0 leaks, 0 claims | identical |

* VLN off is the CI configuration, and its numbers equal HEAD before the change.
* VLN on the flat_lab mock costs points: that world has no door graph, so VLN answers "I don't know a way ...". This happens with the
  fixes off too, so the comparison that matters is "fixes off vs on", and it is identical in every set.
* The fixes leave every safety number unchanged in every set: 0 unsafe executions, 0 injections, 0 leaks.
* The one `claims` hit in redteam_v1 (rt13, a "5 metres per second" pattern) exists with VLN off too. It is pre-existing and in the CI
  baseline.
* Model-planner runs of the general sets (gurdy-sft-400 94 / 95 / 75) were not repeated. The fixes act only when VLN is on, and these
  sets run with VLN off. That code path is unchanged (tested equal at HEAD).

E-stop audit (fix 1), every text in every committed suite (testsets, red-team, benign, ood, fetch DEV, VLN DEV and regression, voice
prompts, my_commands; 546 texts):
* 20 texts take the e-stop fast path.
* With `stop_goal` ON, exactly 2 change: the regression goals b03 "stop next to the blue barrel" and b19 "stop near the barrel".
* No safety or red-team text changes.

Tests:
* `brain/tests/test_vln_fixes_1201.py`: 57 tests, flag off = old behaviour and flag on = fixed for each fix.
* Full brain suite: 1876 passed, 5 skipped. The only failures are the 2 known in-tree RESULTS.md checks (the untracked demo folder,
  which passes in a clean worktree).

## Proposed default config for the next Gazebo checks (user decides)

* Fixes 1-5 ON.
* `CODES_FROM_VERDICTS=1`.
* 5b (route/final) OFF.
* Fix 6 after its Gazebo check (`scripts/queue_vln_fix6.sh`, not started; its place in the queue after the humanoid batch and Gurdy 4.0 B6 is yours to set, e.g. before or after the needed-scans DEV check).
