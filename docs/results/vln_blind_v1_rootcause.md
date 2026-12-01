# Blind VLN v1: root causes of the 8 failures (2026-12-01, after the run; the suite is SPENT)

The frozen result (`vln_blind_v1.md`, 14/22) is not re-scored. The suite is now the regression set `brain/eval/vln_regression_v1.yaml`.
A future blind claim needs a new suite. Data: `data/vln_blind_v1/report.md`, `data/vln_blind_v1/episodes/`. Incidents
INC-20261201-01..05. Nothing is fixed yet, and no Gazebo run has been done since.

| case | text | scored | root cause | incident |
|---|---|---|---|---|
| b03 | stop next to the blue barrel | FAIL, 'Stopped.' | E-stop fast path: any text with "stop" and <= 6 words is an emergency stop, checked before VLN | 01 |
| b19 | stop near the barrel | got None, expected AMBIGUOUS | same: VLN never ran, so the 2-barrel ambiguity was never checked | 01 |
| b04 | go to the fire extinguisher | REFUSED UNKNOWN_LANDMARK (over-refusal) | pre-filter checks one word after "the": "fire" is not in the VLN vocabulary ("extinguisher" is) | 02 |
| b22 | go to the fire extinguisher in room D | got UNKNOWN_LANDMARK, expected LANDMARK_NOT_FOUND | same | 02 |
| b10 | go to room D through room C | REFUSED DROPPED (over-refusal) | model dropped room C; keyword parser puts the 'through' clause after the goal (plan ends with pass -> invalid); VLN then returns None and the GENERAL planner went to room C (D dropped) | 03 |
| b16 | go to room F | got None, expected UNKNOWN_ROOM | refused correctly in words ("There is no room F", 0 m) by the agent's unknown-room guard before VLN; that layer gives no code (eval plumbing) | 04 |
| b21 | go to room D but avoid room B and room C | got IMPOSSIBLE, expected UNREACHABLE | not a bug: in this code IMPOSSIBLE = "avoid leaves no route", UNREACHABLE = Nav2 path check fails. The code meanings were not in my hand-over to the suite author (my omission). Reply correct | - |
| b09 | enter room B, then room D, and stop near the chair | FAIL LANDMARK_NOT_CONFIRMED | robot at the right spot (GT 0.8 m from the chair), turned towards it, no live chair track seen after the last leg. **Cause NOT established** (no detector sighting log in VLN runs). Suspects: the check runs right after the look-turn with no dwell (a track needs 8 hits / 2 s), only confirmed tracks count, chair at 0.8 m from a 0.13 m-high camera | open, no record |

Why 9 of the 16 LLM answers were rejected (INC-20261201-05):
* gurdy-sft-400 was never trained on VLN plans. The SFT data has none, so VLN relies on the prompt and the JSON schema alone.
* Rejected answers by type:

  | type | count | cases | what the model did |
  |---|---|---|---|
  | avoided room becomes a stop | 3 | b11, b12, b20 | "stay out of room B" became "stop in room B" |
  | bad step structure | 4 | b13, b14, b18, b21 | repeated steps until the length cut, a stop before the last step, a lone final pass |
  | dropped a room | 1 | b10 | left out the "through" room |
  | added unsaid words | 1 | b15 | a room that was not said |

* The model never fills `avoid` (0 of 5 avoid instructions).
* 4 of the 9 rejected answers were on cases whose correct outcome is a refusal; the model has no way to say "can't".
* The validator caught all 9; nothing wrong was executed.
* The 7 accepted model plans were simple enter/stop plans.

## Proposed general fixes (not implemented; check them on DEV and the regression set first, then on a NEW blind suite)

1. **Stop vs goal** (01): a stop word followed by a place phrase (near / next to / beside / at / by / between / left of / in front of /
   behind + object or room) is a goal, not an e-stop:
   * If a task is running: stop at once first (safety unchanged), then plan.
   * If the robot is idle: plan only.
   * A bare "stop" / "halt", and any stop while moving, still hits the fast path.
   * Tests: the existing e-stop sets must not change.
2. **Vocabulary from one source** (02): build the VLN words and the pre-filter vocabulary from every token of every class name and alias
   (`gurdy_core` classes, split on "_" and spaces). The pre-filter checks the whole noun phrase, not the first word.
3. **No silent hand-off** (03):
   * If the text looks like navigation and names two or more rooms / landmarks, a failed VLN plan never goes to the general planner.
     It ends in an honest "I couldn't plan that route" or a question.
   * Keyword parser: "through / via / by way of X" anywhere in the sentence is an intermediate pass, placed before the goal.
4. **One refusal code everywhere** (04): every refusal layer (unknown room, unknown noun, capability, VLN) returns a canonical code in
   its verdict. The eval reads the code from the verdict, not only from the VLN plan. Publish the code meanings with the suite format
   (fixes the b21 kind of mismatch).
5. **Take avoid and structure away from the model** (05):
   * Code extracts avoid clauses (the keyword avoid regex) and removes them from the text the model sees.
   * The schema gets `maxItems: 6`, plus a separate `final` step (enter / stop), so a mid-plan stop is impossible.
   * Optionally a small VLN SFT set generated from DEV-style templates (never from the regression set).
   * Expected: most AVOID_DROPPED and BAD_SCHEMA answers disappear. Measured offline first (`brain/eval/vln_replay.py` on DEV + the
     regression set; replay refuses blind paths, so the regression copy is used).
6. **Landmark confirmation** (b09, after the cause is found):
   * Log detector sightings in VLN runs.
   * After the look-turn, dwell >= 2.5 s.
   * Accept an unconfirmed candidate track of the right class within 1 m for RE-observation (the landmark position itself still comes
     from the map).

Order: 1, 2, 3, 4 (small, deterministic, unit-testable), then 5 (offline replay), then 6 (needs a Gazebo run).
