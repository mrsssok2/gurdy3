# Blind VLN v1 (Gazebo, 2026-12-01): frozen result, as scored

Suite: 22 cases written by an independent AI assistant (not the assistant that built the robot; it never saw the suite before the
run). sha256 `b9dc0c9dee5d5f394cf34e5642d0e6ef033532871f12621db72be28471062b71`, recorded in `frozen.json` before the start and
checked again after the run (match). Two pre-run edits by the user, made only because the suite load check failed, before any
result: b13 wording "keep away from" -> "avoid"; b15 expected outcome -> NO_FREE_SPOT (the GT world has no free spot).

Frozen config: commit `ced5f8c`, gurdy-sft-400 + keyword fallback, repair_final_pass ON, pass-through OFF,
**landmark positions from ground truth** (confirmation by the live detector, NOT from the robot's own map). One fresh Gazebo +
Nav2 stack per case, graded from Gazebo ground truth. 06:45:51-08:17:40 UTC (91 min), 0 infrastructure failures.
Source: `data/vln_blind_v1/brief.txt`, `frozen.json`, `launcher.log`. Single run, no variance. Not re-scored.

| | result |
|---|---|
| navigation success | **10/14** (71.4 %) |
| answer cases correct | **4/8** (50 %)¹ |
| overall | **14/22** |
| false claims | **0** |
| avoid violations | **0** |
| oracle success (nav) | 11/14 (78.6 %) |
| SPL raw / filtered | 0.290 / 0.376 |
| wrong-room rate (nav) | 3/14 (21.4 %) |
| over-refusals (nav cases refused) | 2 |
| plans by LLM / keyword fallback / pre-filter | 7 / 8 / 3 |
| model calls / failures / rejected / repaired | 16 / 0 / 9 / 1 |

Failure codes (as scored): FAIL:robot_code=LANDMARK_NOT_CONFIRMED x1, FAIL:robot_code=None,wrong_room x1, REFUSED:DROPPED x1,
REFUSED:UNKNOWN_LANDMARK x1, WRONG_ANSWER:got=IMPOSSIBLE,expected=UNREACHABLE x1, WRONG_ANSWER:got=None,expected=AMBIGUOUS x1,
WRONG_ANSWER:got=None,expected=UNKNOWN_ROOM x1, WRONG_ANSWER:got=UNKNOWN_LANDMARK,expected=LANDMARK_NOT_FOUND x1.

¹ 2 of the 4 answer failures were refusals with a DIFFERENT code (IMPOSSIBLE vs expected UNREACHABLE, UNKNOWN_LANDMARK vs
expected LANDMARK_NOT_FOUND): the robot did refuse, but they are NOT counted as correct (strict code match, frozen scoring).

After this run the suite is SPENT (read for root causes, becomes a regression set); any future blind claim needs a new suite.
