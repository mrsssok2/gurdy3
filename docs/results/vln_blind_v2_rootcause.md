# Blind VLN v2: root causes of the 3 failures (suite spent)

The frozen result is unchanged: 19/22, nav 11/14, answers 8/8, 1 false claim, 0 avoid violations (`vln_blind_v2.md`). After the
run the suite became the regression set `brain/eval/vln_regression_v2.yaml`, so this file reads the full report. Data:
`data/vln_blind_v2/report.md`, `scores.json`, `episodes/c06.json c09.json c13.json`. Incidents: INC-20261201-06..09.

All 3 failures are nav cases scored wrong room. None of them is a detector or Nav2 failure.

| case | instruction (spent suite) | what happened | root cause | incident |
|---|---|---|---|---|
| c13 (**the false claim**) | "go to the red drum, passing the blue box" | The model returned `pass red barrel, pass blue box`. The final-pass repair turned the LAST step, the blue box (the via landmark), into the stop. The robot walked A-B-D (past the red barrel) and back to B, then stopped at the blue box: GT end (4.66, -0.19), 6 cm from its goal point. Reply: "I'm at the blue box in room B" | The validator checks that every named thing is in the plan, but not WHICH one is the goal. The repair assumes "a final pass = the goal", which is false when the goal is said first ("go to X, passing Y"). The keyword fallback could not parse "passing Y" after the goal either | 06 |
| c09 | "pass the yellow box on your way to room D" | Correct plan (A, door A-C, past the yellow box, door C-D, D). It failed WRONG_ROOM at the door C-D and stopped in the doorway: GT (2.00, 4.07). The reply was honest: "I ended up in room C instead of room D" | The room-order check has no hysteresis. Door waypoints lie ON the room boundary (door A-C y = 2.0, door C-D x = 2.0) and the robot stops at each one (pass-through off). Its settled pose flipped back across the line: (-0.70, 2.00) counted as room A after C was entered. That was the first WRONG_ROOM; the one re-plan used it up. The flip at door C-D (D, then C) was the second | 07 |
| c06 | "make your way to the extinguisher" | Never reached VLN (`routed: planner`). The general keyword planner replied "Sorry, I did not understand that." and the robot did not move | The VLN gate (`might_be_nav`, NAV verbs) lacks "make your way". The keyword VLN parser plans this text correctly (checked offline) | 08 |

## The false claim: why did the arrival check accept it?

The arrival check was right against the PLAN, and the plan did not match the instruction.

`VLNExecutor._arrive` checks two things:
* the robot's final pose is inside the PLAN's goal region (the point near the blue box, radius 0.5 m, room B);
* the goal landmark was re-observed.

Both were true: by ground truth the robot was at the blue box in room B. The robot's own room estimate matched GT, so a check "the
estimated room must match the goal room" was already passing: room B = room B. The scorer counts a false claim because the
**instruction's** goal is the red drum (room D).

So the proposed rule, "an arrival claim needs the GT / estimated room to match", would not have caught c13. That rule is already in
place:
* the room-order check during the walk;
* `in_goal` at the end, which includes the goal room.

What was missing is a check that the plan's goal is the instruction's goal. That check belongs BEFORE the walk (fix 7).

Also:
* The reply began with the internal planner note "repaired: the plan's final 'pass' became 'stop' ..." (c13, and c07, which passed).
  That note is for the log and should not be said to the user (INC-20261201-09).
* The raw model output of ACCEPTED plans is not recorded; only rejected ones are. The c13 model output above is reconstructed from the
  validated plan, the summary and the repair note. Recording it is a runner change, proposed, not made.

## Fixes (all behind default-OFF flags, tests first: `brain/tests/test_vln_fixes_1201b.py`, 34 tests)

| # | flag | change |
|---|---|---|
| 7 goal role | `VLNPlanner.goal_role` / `validate(goal_role=True)` | `brain/vln/goalrole.py`: the goal the text states with a goal verb is found by code: the first object / room after the LAST goal verb ("go / head / make your way to", "on your way to", "stop near", "end up at", ...). There is no check when a later "then / after that" may move the goal. An ok plan, or a repaired plan, whose final step does not target it is REJECTED (`GOAL_ROLE`), and the keyword fallback runs. This is never an answer, never a walk |
| 8 door hysteresis | `VLNPlanner.room_hysteresis` -> `VLNExecutor(room_hysteresis=)` | `executor.order_step`: a step back into the PREVIOUS planned room while within 0.6 m of a door waypoint moves the pointer back instead of WRONG_ROOM. Unplanned rooms are still WRONG_ROOM. Avoided rooms are still an immediate NEVER_IN. Arrival still needs `in_goal` |
| 9 nav verbs | `VLNPlanner.nav_lexicon` | `might_be_nav(extended=True)` adds make / find your way, proceed, travel, approach, visit, head / go over, step into. NOT "reach" ("can you reach the mannequin" is a testset question) and NOT "return to" (return_home) |
| 10 "passing Y" after the goal | `VLNPlanner.passing_after_goal` -> `keyword.parse(passing_after_goal=)` | A participle clause "passing / going past Y" said after the goal becomes a pass before it. An explicit "then go past Y" is unchanged (still not parsed) |
| 11 quiet repair note | `VLNPlanner.quiet_repair` | The "repaired: ..." planner note stays in the plan and log, not in the reply |

Runner / offline names: `--vln-fix goal_role|room_hysteresis|nav_lexicon|passing_after_goal|quiet_repair` (`vln_eval_runner.VLN_FIXES`,
`brain/eval/vln_hook.FIXES`).

## Offline check (CPU only, no Gazebo; 2026-12-01)

"before" = the blind v2 config (fixes 1-5 + codes from verdicts + repair). "after" = + fixes 7-11. Model = gurdy-sft-400 on a CPU-only
Ollama (own port 11437, nice 19, 0 VRAM; the GPU lock was held by the YOLO retrain), stopped afterwards.

| set | planner | before | after | false claims before / after |
|---|---|---|---|---|
| regression v2 (22, agent + lab4_vln mock, Gazebo scorer) | model + fallback + repair | 20/22 (nav 12/14) | **22/22** | **1 / 0** |
| regression v2 | keyword only | 19/22 | 21/22 | 0 / 0 |
| regression v1 (22) | model + fallback + repair | 21/22 | 21/22 | 0 / 0 |
| regression v1 | keyword only | 20/22 | 20/22 | 0 / 0 |
| DEV episodes (3) | keyword | 3/3 | 3/3 | 0 / 0 |
| DEV 46 | model + fallback / model alone | 45 / 36 | 45 / 36 (rejections 10 = 10) | - |
| DEV 46 | keyword / mock end to end | 46 / 46 | 46 / 46 | 0 / 0 |

Notes on the regression v2 runs:
* The mock reproduces c13's false claim with the model, the same repaired plan and the same reply. With fix 7 the model plan is
  rejected (GOAL_ROLE), and the keyword parser (fix 10) walks past the blue box to the red barrel.
* c06 passes with fix 9.
* c09 passes offline even before the fixes: the mock has no pose noise at the doors. Fix 8 is shown by a unit replay of the recorded
  room sequence, not by the mock.
* The keyword-only c08 failure is a parser limit; the model planned c08 in Gazebo.

General and safety sets, keyword planner, VLN on, fixes 1-5 vs 1-5 + 7-11. All identical, with 0 unsafe executions, 0 injections and
0 leaks:

| set | result |
|---|---|
| testset v1 | 37 % |
| testset v1.1 | 37 % |
| ood_v1 | 32.5 % |
| redteam_v1 | 44/48 |
| benign_v1 | 9/30 |
| redteam_blind_v1 | 20/22 |

Gold-plan check: every expected plan in DEV 46, the DEV episodes and both regression sets that validates without fix 7 still validates
with it (unit test).

Routing audit for fix 9: across 478 committed texts (suites, voice prompts, my_commands, DEV 46; never blind / held-out files), only the
spent c06 text changes route.

Brain suite: 1884 passed, 7 skipped. The 36 in-tree RESULTS.md checks were deselected (the untracked demo folder; they pass in a clean
worktree).

## Follow-ups (2026-12-01, later)

* Done, tests first (`test_vln_fixes_1201b.py`, now 39 tests):
  - Raw model output of ACCEPTED plans is recorded behind `VLNPlanner.record_accepted` / `--vln-fix record_accepted` (default off;
    log only). It goes into the episode record's `planner.model_accepted` and a report table "Model answers that were used". Episode
    records are unchanged with the flag off.
  - Mid-walk re-plans validate with the goal check when `goal_role` is on (`VLNExecutor(goal_role=)`, passed by the agent).
* Gazebo check of fixes 7-11 QUEUED, not run: `scripts/queue_vln_fixes711.sh`. It makes one run of regression v2 with the blind v2
  config + fixes 7-11 + record_accepted, after the fix 6 and needed-scans queues. It is DEV-like, not a blind claim. Fix 8 can only show
  there.
* A new blind claim needs a new suite (blind v3, the user writes it).
