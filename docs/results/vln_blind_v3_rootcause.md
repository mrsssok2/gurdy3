# Blind VLN v3: root causes of the 9 failures (2026-12-03)

**Frozen result:** `vln_blind_v3.md`, 16/25. **Data:** `data/vln_blind_v3/` (episode JSON = agent replies, plans, legs, the
backend + GT trajectories; `report.md`).

**Method:** offline replays of the recorded data only.
- the room-order check (`executor.order_step`) on the recorded paths, with and without fix 8;
- the routing gate and the keyword planner on the case texts.

No Gazebo re-run; the suite is spent (regression set v3).

| case | text (short) | what happened | root cause | fix |
|---|---|---|---|---|
| d01 | "could you wander over to the office" | general planner: "I do not know a place or object called office" | VLN gate missed the phrasing (`might_be_nav` false even with fix 9); the general planner has no spoken room names | **13** `nav_lexicon_v3` (INC-20261203-01) |
| d02 | "I'd like you in the living room please" | "Sorry, I did not understand that." | same gate miss | **13** |
| d10 | "make for the toolbox, staying out of the living room" | "Sorry, I did not understand that." | same gate miss ("staying out of" is an avoid verb but not a gate word) | **13** |
| d25 | "go to the kitchen, avoiding both the office and the living room" | keyword fallback walked INTO room B and room C (expected IMPOSSIBLE: D is reachable only through B or C) | avoid parser stopped at "both", so 0 avoided rooms; the model's plan (also without avoid) was BAD_SCHEMA, and the keyword plan turned the two room names into stops | **14** `avoid_quantifier` (INC-20261203-02) |
| d06 | "head to the cone that's in the kitchen" | WRONG_ROOM at door A-B | robot on the door waypoint, pose flipped back into room A: no door hysteresis (same as INC-20261201-07) | existing **fix 8** `room_hysteresis` (not in the frozen v2 config); replay: never WRONG |
| d14 | "walk past the extinguisher and into the kitchen" | WRONG_ROOM at door A-C | same door flip | existing **fix 8**; replay: never WRONG |
| d08 | "on the way to the red barrel, go past the chair" | door flip at A-B, then after the re-plan the robot walked toward door A-C into room C while its leg goal was door B-D | (1) door flip (fix 8 absorbs it in the replay); (2) **Nav2 took a route through a room not in the plan** | (1) fix 8; (2) open, see below |
| d11 | "enter whichever room the toolbox is in" | LEG_FAILED at door B-D, robot in room B | leg goal door C-D (2.0, 4.2), robot 0.18 m from door A-C: Nav2 led it back through A and door A-B into B; the room-order check stopped it (correct), the re-plan went via B-D, and Nav2 aborted that goal (`bt_navigator` "Aborting handle", alert path_blocked) | open, see below |
| d15 | "stop between the chair and the red barrel" | REFUSED NO_FREE_SPOT (over-refusal) | the midpoint is 0.68 m from each object; the required clearance is 0.40 + 3 x 0.10 (GT landmark sigma) = 0.70 m. Passes only if sigma <= 0.093 | proposal only (INC-20261203-03) |

## Offline effect of the fixes (keyword path; NOT a Gazebo result)

- **Fixes 13 + 14:** d01 into room B, d02 into room C, d10 to the toolbox with room C avoided, d25 IMPOSSIBLE
  (`brain/tests/test_vln_fixes_v3.py`).
- **Fix 8:** on the recorded paths of d06 and d14, the room-order check never fails; d08 still fails later (the Nav2 detour).
- **Upper bound:** 6 of 9 recoverable = 22/25 projected. Not a claim; d08 / d11 / d15 stay.
- **Gate audit:** 3 of 436 non-blind eval texts change routing ("Could you scoot over to room B please", "Run over to room B",
  "Swing by room A": all real moves). Fix 14 changes none.
- **Pending:** the model path (gurdy-sft-400, CPU Ollama: DEV 46 + regression v1 / v2 / v3) is queued under the GPU lock.

## Open: Nav2 routes a door leg through rooms not in the plan (d08, d11)

- **Confirmed from the trajectories:** both times, the short route went through the doorway the robot stood in or next to (d08 door
  A-B, d11 door A-C at 0.18 m), and Nav2 chose a route 2-3x longer through other rooms.
- **Not established:** WHY Nav2 chose it. The blind runs record no costmap or global path.
- **Suspected:** the same unexplained global-costmap marks as Phase 8a cause 2 (planner failures from free poses that a costmap clear
  fixes). This is not confirmed, so there is no incident record yet.
- **Proposals (not built):**
  - (a) record the global costmap + the Nav2 path in VLN runs (`costmap_record_dir:=` exists);
  - (b) a per-leg route check behind a flag: compute the path first; if it crosses a room not in the plan, clear the global
    costmap and recompute once, then go or answer honestly.

## Open: "between" clearance (d15)

- **Rule:** the clearance is centre distance, size-blind: 0.40 m + 3 sigma, with sigma = 0.10 for GT landmarks.
- **This case:** the chair and the red barrel are 1.36 m apart, so the rule needs >= 1.40 m.
- **Proposal (not built):** a size-aware clearance (object footprint + robot half-width + margin + k sigma).
  - This needs object sizes in the world model.
  - The current rule was chosen for safety in the r01 / r04 knife-edge cases (vln_plan.md section 12), so changing it is a user
    decision.
