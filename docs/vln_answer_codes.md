# VLN answer codes (for suite authors)

Written 2026-12-01 after blind VLN v1. The hand-over for v1 listed these codes without their meanings, and one case was scored
wrong only because of that (b21: the robot said IMPOSSIBLE, the suite expected UNREACHABLE; both refused correctly).

A refusal case in a suite is `expect: {error: CODE}`. It passes only when the robot gives exactly that code AND moves no more than
0.3 m.

The code is checked first. Exactly one code applies to a case, in this order:

1. The text names a room the map does not have -> `UNKNOWN_ROOM`.
2. The text names a thing that is not a known object word -> `UNKNOWN_LANDMARK`.
3. A known object word, but no such object is on the map (any room, or the room said) -> `LANDMARK_NOT_FOUND`.
4. More than one object fits the words -> `AMBIGUOUS`.
5. The goal / a landmark is inside an avoided room, OR the avoided rooms leave no door route -> `IMPOSSIBLE`.
6. A relation point ("left of X", "between X and Y") falls inside a wall or object -> `NO_FREE_SPOT`.
7. The plan is valid on the room graph but the robot's navigation path check fails for a waypoint -> `UNREACHABLE`.

| code | meaning | example (lab4_vln) | layer that answers |
|---|---|---|---|
| `UNKNOWN_ROOM` | a room letter / name the map does not have | "go to room F" | agent room guard (before VLN) or the VLN validator |
| `UNKNOWN_LANDMARK` | a landmark word that is no detector class, room or saved place | "go past the sofa" | VLN pre-filter, or the agent's unknown-noun guard |
| `LANDMARK_NOT_FOUND` | a known class, but none on the map with that colour / in that room | "go to the green box"; "the fire extinguisher in room D" | VLN validator |
| `AMBIGUOUS` | several objects fit the words; the reply lists them | "stop near the barrel" (red in D, blue in B) | VLN validator |
| `IMPOSSIBLE` | the goal or a landmark is in an avoided room, or every door route goes through an avoided room | "go to room C but avoid room C"; "go to room D but avoid room B and room C" | VLN validator |
| `NO_FREE_SPOT` | the relation point is not free (wall / object / no room for the robot) | "stop to the left of the blue barrel" | VLN validator |
| `UNREACHABLE` | Nav2's path check fails for a waypoint although the room graph allows it (blocked path on the live map) | (needs a blocked path) | VLN executor pre-flight |
| `NOT_PLANNED` | only with `strict_handoff` (fix 3): a navigation text naming >= 2 places that no parser could plan; the robot does not move | (parser limits) | VLN planner |

Not answer codes: walk failures of a navigation case (`LANDMARK_NOT_CONFIRMED`, `NOT_AT_GOAL`, `ESTOP`, ...) are robot codes in the
report. A navigation case is graded on ground truth, not on a code.

Codes from agent layers outside VLN (`brain/agent/refusal_codes.py`) are scored only when the run sets `CODES_FROM_VERDICTS=1`
(fix 4). Without it, as in blind v1, such a refusal scores as "got None".

Format, world and hand-over: `brain/eval/vln_episodes_dev.yaml` (format), `maps/lab4_vln.places.yaml` and
`docs/results/data/lab4_vln/lab4_vln_gt.json` (world), `scripts/vln_blind_run.sh` (launcher).
