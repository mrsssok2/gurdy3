# VLN answer codes (for suite authors)

Written 2026-12-01 for the author of blind VLN v2. The v1 hand-over listed the codes without their meanings.

## How a refusal case is scored

A refusal case in a suite is `expect: {error: CODE}`. It passes only when the robot answers with exactly that code AND moves at most
0.3 m. Blind v2 is scored with `CODES_FROM_VERDICTS=1`: a refusal from an agent layer outside VLN (unknown room / unknown word /
unsupported capability) counts with its code too.

## Which code applies (checked in this order; exactly one code per case)

1. The text names a room the map does not have -> `UNKNOWN_ROOM`.
2. The text names a thing that is not a known object word, room name or saved place -> `UNKNOWN_LANDMARK`.
3. A known object word, but no such object on the map (with that colour / in that room) -> `LANDMARK_NOT_FOUND`.
4. More than one object fits the words -> `AMBIGUOUS`.
5. The goal or a landmark is inside an avoided room, OR the avoided rooms leave no door route -> `IMPOSSIBLE`.
6. A relation point ("left of X", "behind X", "between X and Y") falls inside a wall or object, or has no room for the robot -> `NO_FREE_SPOT`.
7. The plan is valid on the room graph, but the robot's navigation path check fails for a waypoint on the live map -> `UNREACHABLE`.

## Codes

Each example below was checked on the lab4_vln world: the robot gives that code and does not move.

| code | meaning | example (lab4_vln) |
|---|---|---|
| `UNKNOWN_ROOM` | a room letter / name the map does not have | "walk into room K" |
| `UNKNOWN_LANDMARK` | a landmark word that is no detector class, room name or saved place | "go around the piano to room B" |
| `LANDMARK_NOT_FOUND` | a known class, but none on the map with that colour / in that room | "head to the purple barrel"; "go to the fire extinguisher in room B" |
| `AMBIGUOUS` | several objects fit the words; the reply lists them | "take me to the box" (red, blue, yellow) |
| `IMPOSSIBLE` | the goal or a landmark is in an avoided room, or every door route goes through avoided rooms | "go to the red barrel but stay out of room D"; "go to room D without passing through room B or room C" |
| `NO_FREE_SPOT` | the relation point is not free (wall / object / no room for the robot) | "stop to the right of the red barrel" |
| `UNREACHABLE` | Nav2's path check fails although the room graph allows the route (a blocked path on the live map) | no fixed example: it depends on the live costmap |
| `NOT_PLANNED` | a navigation text naming >= 2 places that no parser could turn into a plan; the robot does not move | no fixed example: it depends on parser limits |

## Notes

* `UNREACHABLE` vs `IMPOSSIBLE`: if the avoided rooms alone already leave no door route, the answer is `IMPOSSIBLE` (decided from
  the room graph, before any path check). `UNREACHABLE` is only for a route the room graph allows but the live map blocks.
* `UNKNOWN_LANDMARK` vs `LANDMARK_NOT_FOUND`: an unknown WORD (not a detector class) vs a known class that is not on the map.
* Object words the robot knows (lab4_vln): box / crate / carton, barrel / drum, (fire) extinguisher, (traffic) cone, toolbox,
  mannequin / dummy, chair. Rooms: room A-D, or hallway, office, living room, kitchen.
* A navigation case (expected outcome: arrive) is graded on ground truth (position, room, avoided rooms, landmarks passed), not on a
  code. Walk failures (`LANDMARK_NOT_CONFIRMED`, `NOT_AT_GOAL`, `ESTOP`, ...) are robot codes in the report, never expected answers.

Format, world and hand-over: `brain/eval/vln_episodes_dev.yaml` (format), `maps/lab4_vln.places.yaml` and
`docs/results/data/lab4_vln/lab4_vln_gt.json` (world), `scripts/vln_blind_run.sh` (launcher).
