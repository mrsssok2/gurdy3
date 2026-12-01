# Blind VLN v2 (Gazebo, 2026-12-01): frozen result, as scored

Suite: 22 cases written by an independent AI assistant (not the assistant that built the robot; per the suite header it
was written from `docs/vln_answer_codes.md` and the world list only). The builder assistant never opened it before the run.
sha256 `9f95628ac0fd90b08d065f135e127a60f19f155c561a4d9ce027cdaf61a22019`, recorded in `frozen.json` before the start and
checked again after the run (match).

Frozen config (`CONFIG=v2`): commit `3b5af09`, gurdy-sft-400 + keyword fallback, repair_final_pass ON, pass-through OFF,
**landmark positions from ground truth**, VLN fixes 1-5 ON for this run (stop_goal, vocab_phrases, via_first, strict_handoff,
avoid_by_code; file defaults stay off), route_final (5b) OFF, CODES_FROM_VERDICTS=1. Brief "config check: OK" (eval meta.json =
frozen config). One fresh Gazebo + Nav2 stack per case, graded from Gazebo ground truth. 10:27:53-12:17:49 UTC (109 min),
0 infrastructure failures. Source: `data/vln_blind_v2/brief.txt`, `frozen.json`, `launcher.log`. Single run, no variance. Not re-scored.

| | result |
|---|---|
| navigation success | **11/14** (78.6 %) |
| answer cases correct | **8/8** (100 %) |
| overall | **19/22** |
| false claims | **1** |
| avoid violations | **0** |
| oracle success (nav) | 13/14 (92.9 %) |
| SPL raw / filtered | 0.335 / 0.425 |
| wrong-room rate (nav, scorer) | 0.143 (2/14) |
| over-refusals (nav cases refused) | 0 |
| plans by LLM / keyword fallback / pre-filter | 13 / 6 / 1 |
| model calls / failures / rejected / repaired | 19 / 0 / 6 / 2 |

Failure codes (as scored): FAIL:robot_code=ARRIVED,wrong_room x1, FAIL:robot_code=None,wrong_room x1, FAIL:robot_code=WRONG_ROOM x1.
Unused model answers: rejected BAD_SCHEMA x5, DROPPED x1.

The false claim: in one case the robot reported arrival (code ARRIVED) while ground truth put it in the wrong room.

Not comparable one-to-one with blind v1 (14/22): different suite, different author, different config.
After this run the suite is SPENT (read for root causes, becomes a regression set); any future blind claim needs a new suite.
