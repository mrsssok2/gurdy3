# VLN fixes 7-11 in Gazebo: regression v2 (spent blind v2 suite)

Run 2026-12-01 20:33-22:14 UTC, one pass, `scripts/queue_vln_fixes711.sh` (log `data/vln_fixes711_queue/`), commit a30601b (tracked
files clean; "dirty" in meta.json = untracked files only). Config: blind v2 config (gurdy-sft-400 + keyword fallback +
repair_final_pass, fixes 1-5, codes from verdicts, landmarks from GT, pass-through off) **+ fixes 7-11 + record_accepted**. Data:
`data/vln_fixes711_reg_v2/` (report.md, summary.json, scores.json, episodes).

**This is DEV-like, not a blind result.** The suite is spent: its 3 failures were root-caused and fixes 7-11 were written for them.
The frozen blind v2 result (19/22) stands. A new claim needs blind v3.

## vs the frozen blind v2 run (same suite, same world)

| metric | blind v2 (fixes 1-5) | regression v2 (fixes 1-5 + 7-11) |
|---|---|---|
| overall | 19/22 | **22/22** |
| navigation | 11/14 | 14/14 |
| answers / refusals | 8/8 | 8/8 |
| false claims | 1 (c13) | **0** |
| wrong-room rate (nav, scorer) | 0.143 (2/14; c09 also ended with robot code WRONG_ROOM) | **0** (0/14) |
| avoid violations | 0 | 0 |
| SPL raw / filtered | 0.335 / 0.425 | 0.444 / 0.572 |
| infrastructure failures | - | 0 |

The three blind v2 failures:

| case | blind v2 | now | what decided it |
|---|---|---|---|
| c13 "go to the red drum, passing the blue box" | false claim (stopped at the blue box) | SUCCESS at the red barrel, passed the blue box | fix 7: the model plan (`pass red barrel, pass blue box`) was REJECTED (GOAL_ROLE); fix 10: the keyword parser planned blue box -> red barrel |
| c09 "pass the yellow box on your way to room D" | WRONG_ROOM in door C-D | SUCCESS | fix 8: rooms seen A, C, A, C, D, C, D = flips back across door A-C and door C-D, both absorbed by the door hysteresis (model plan used) |
| c06 "make your way to the extinguisher" | never reached VLN | SUCCESS | fix 9: the VLN gate knows "make your way" (model plan used) |

Planned by: LLM 13, keyword fallback 7, pre-filter 1 (+ 1 answered by the room check). Model calls 20, failures 0, rejected 7
(GOAL_ROLE 1, BAD_SCHEMA 5, DROPPED 1), repaired 1 (c07). With `record_accepted` the raw model output of every used plan is in the
report now.

## Notes

* One run (n = 1 per case); single pass, no variance.
* c13 succeeded but slowly: 44.1 m raw path vs 9.1 m reference, 503 sim s (door A-B leg ~140 s, final leg ~265 s). Cause not looked
  at.
* Of the 8 refusals, 6 were answered by the keyword fallback after the model's plan was rejected (mostly BAD_SCHEMA: the model ends
  with `pass`). The model alone still cannot express these answers; the planned LoRA fine-tune (`vln_sft_plan.md`) targets that.
* Fix 8 now has its Gazebo evidence (c09). It could not be shown on the mock.
