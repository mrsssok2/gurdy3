# VLN DEV Gazebo rerun 2026-11-30 (after the INC-20261130-02 fixes)

Run `brain/runs/vln_eval/20261130_125827` (evidence copied to `docs/results/data/vln_dev_1130b/`), queued by `scripts/queue_1130.sh`
(started 12:58 UTC after 300 s with the GPU lock free and load1 < 8). Code 9fd64e9 (`dirty: True` in meta.json = untracked files only).
Config = the candidate to freeze: `MODEL=gurdy-sft-400`, keyword fallback, `REPAIR_FINAL_PASS=1`, landmarks gt, pass-through off.
DEV suite (3 episodes, NOT held-out); graded from Gazebo ground truth. The report (`data/vln_dev_1130b/report.md`) is kept as generated.

## LLM path

* Warm-up with num_ctx 2048 (= the client's), then the preflight inside the container: PASS, 1 call, 0 failures, 1.02 s,
  plan `{"kind":"go","steps":[{"action":"enter","target":{"room":"room D"}}]}` (`data/vln_dev_1130b/llm_preflight.json`).
* Model calls 2, transport failures / timeouts 0, rejected 1, repaired 0; latencies 1.70 s / 1.60 s (the 20 s client timeout was never near).

| episode | instruction | planned by | model calls / failures / rejected | result (GT) |
|---|---|---|---|---|
| dev_kitchen_chair_barrel | go to the kitchen, past the chair, stop near the red barrel | **LLM** | 1 / 0 / 0 | SUCCESS, SPL 0.425 raw / 0.529 filtered |
| dev_kitchen_avoid_office | go to the kitchen but stay out of the office | keyword fallback (model plan rejected by the validator) | 1 / 0 / 1 | SUCCESS (route A-C-D, room B avoided), SPL 0.474 / 0.565 |
| dev_unknown_sofa | go past the sofa to the office | unknown-landmark pre-filter, no model call (report says "keyword") | 0 / 0 / 0 | correct refusal UNKNOWN_LANDMARK, moved 0.0 m |

Totals: success 2/2, refusal 1/1, 0 false claims, 0 wrong rooms, 0 avoid violations, 0 infra failures.
The "LLM path not exercised" banner is absent (1 plan by the LLM).

## What this run cannot tell

* **Why the model's plan for dev_kitchen_avoid_office was rejected**: the runner recorded only the counter, not the model's
  output or the validator's error code. Not reproduced offline (the prompt contains the Gazebo world built by `VLNWorld.from_ros`).
* The third episode is labelled "keyword" in the report but no parser planned it: the pre-filter refuses an unknown landmark
  before any model call (`brain/vln/planner.py`). So the keyword parser actually planned 1 episode, not 2.

## Fixed for future runs (no re-scoring of this run)

* `VLNPlanner.model_errors`: every failed or rejected model answer with its kind, validator error, notes and the raw output
  (2000 chars); the runner stores it in each episode's `planner` record; the report lists them in a table.
* Unknown-landmark refusals get `Plan.source = "prefilter"`; the report counts them on their own row.
* Tests: `brain/tests/test_vln_llm_path.py`.

n = 1 run of 3 DEV episodes: one LLM-planned Gazebo episode shows that the path works on the robot. It does not measure the model.

## Offline replay of the rejected plan (2026-11-30, LLM only, under the GPU lock; explanation only, nothing fixed)

`brain/eval/vln_replay.py` (DEV suites only) sent the same input as in Gazebo: the same room list (the run's sofa reply lists
the same four rooms and names), the same instruction, the planner's own client (temperature 0, num_ctx 2048, JSON schema),
`--repair-final-pass`. Five calls gave the same output each time, 0.35-0.62 s (`data/vln_replay_1130/dev_kitchen_avoid_office.json`):

    {"kind":"go","steps":[{"action":"enter","target":{"room":"room D"}},{"action":"stop","target":{"room":"room B"}}]}

Validator: **AVOID_DROPPED** (room B): the user said "stay out of the office" and the plan has no `avoid`. Instead the model
turned "the office" into a final `stop` IN room B, so this plan would have ended the walk in the room the user excluded.
The rejection was correct and the keyword fallback planned A-C-D. The final-pass repair does not apply: the last step is a
`stop` on a room, not a `pass` on an object. Validated on the ground-truth world, not the live one; this verdict does not
depend on door or object positions. n = 1 instruction; it does not tell how often the model drops an avoid.
