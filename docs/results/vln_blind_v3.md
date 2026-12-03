# Blind VLN v3 (Gazebo, 2026-12-02): frozen result, as scored

**Suite:** 25 cases (15 navigation + 10 answer / refusal), written by an independent AI assistant (coach chat, commit e0f129a).
The builder assistant did not open it before the run. sha256 `4939f32f7dc81111203bc8135f672472d2f6abe4e2f799998e3718c6756ad9ea`,
recorded in `frozen.json` before the start; the regression copy matches it.

**Frozen config (`CONFIG=v2`):**
- commit `41f3810`;
- gurdy-sft-400 + keyword fallback;
- repair_final_pass ON, pass-through OFF;
- **landmark positions from ground truth**;
- VLN fixes 1-5 ON for this run (stop_goal, vocab_phrases, via_first, strict_handoff, avoid_by_code; file defaults stay off);
- route_final OFF;
- CODES_FROM_VERDICTS=1;
- brief "config check: OK".

Fixes 7-11 (after blind v2) were NOT part of this config.

**Run:** one fresh Gazebo + Nav2 stack per case, graded from Gazebo ground truth, 17:22-18:50 UTC (87 min), 0 infrastructure
failures. The report's `dirty: True` counts untracked files; the launcher refuses only modified tracked files. Single run, no
variance. Not re-scored.

**Sources:** `data/vln_blind_v3/` (`brief.txt`, `frozen.json`, `launcher.log`, `report.md`, `scores.json`, `summary.json`,
`meta.json`, the 9 failed episodes).

| | result |
|---|---|
| navigation success | **7/15** (46.7 %) |
| answer / refusal cases correct | **9/10** |
| overall | **16/25** |
| false claims | **0** |
| avoid violations | **0** |
| wrong-room rate (nav) | 7/15 |
| over-refusals | 1 |
| SPL raw / filtered | 0.13 / 0.16 |
| plans: LLM / keyword / pre-filter | 12 / 8 / 1 (LLM rejected 8: BAD_SCHEMA 6, DROPPED 1, UNSAID 1; repaired 5) |

The suite is now SPENT and is the regression set `brain/eval/vln_regression_v3.yaml`. Root causes: `vln_blind_v3_rootcause.md`.
