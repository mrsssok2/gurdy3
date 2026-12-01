# Phase 9b v3.3 result: det_v33_s NOT adopted (det_v32_s stays)

Date 2026-12-01. Plan and pre-registered rule: `phase9b_v33_plan.md`. Trained on Vast (RTX 4090, 40 epochs, fine-tune of det_v32_s;
environment `data/p9b_v33/box_env.md`); evaluated on the laptop (ONNX inference under the GPU lock + quiet gate, after Gurdy 4.0's
red-team v2), `scripts/queue_p9b_v33_unpack.sh`, finished 18:49:45 UTC. Decision by `scripts/p9b_v33_decide.py`, APPLY never set:
`data/p9b_v33/decision.json`. Runtime detector unchanged: det_v32_s.

## Decision vs the rule

| condition | needed | det_v32_s | det_v33_s | result |
|---|---|---|---|---|
| (a) agreed acceptance (`phase9b_v32_vs_v33.md`) | old classes >= det_v2_s - 0.01; small >= 0.80 wrist / 0.70 body | PASS | PASS | PASS |
| (b) mini-cone recall, synth_v33_far test | >= det_v32_s + 0.10 | 0.744 | 0.761 | **FAIL** (+0.017) |
| (c) coloured mini-cone recall, synth_v32 test sets | >= det_v32_s - 0.02 | 0.800 | 0.808 | PASS |

**Switch: no.** (b) fails.

## Far mini-cone recall by distance (synth_v33_far test, 465 cones, conf 0.35)

| distance | instances | det_v32_s | det_v33_s |
|---|---|---|---|
| < 1 m | 77 | 97.4 % | 98.7 % |
| 1-2 m | 139 | 89.9 % | 89.9 % |
| 2-3 m | 139 | 76.3 % | 77.7 % |
| > 3 m | 110 | 36.4 % | 40.9 % |
| all | 465 | 74.4 % | 76.1 % |

Sources: `data/p9b_v33/cone_far_det_v32_s.md`, `cone_far_det_v33_s.md`, `far_det_v3{2,3}_s.json`.

## Observations

* The retrain helped a little at range (> 3 m +4.5 points, 2-3 m +1.4), nowhere near +10.
* The far test set is easier at 2-3 m than the plan assumed: det_v32_s already finds 76.3 % there, vs 60.6 % on the synth_v32_body test
  set that motivated the retrain. Different scenes, so not a like-for-like change; the 2-3 m gap was smaller than planned for.
* Part of the far miss is not learnable from these labels: 42 of 465 cones are UNLABELLED because they are expected to be too small
  (39 of the 110 beyond 3 m); both models find 0 % of them. On labelled cones only, recall is 87.8 % (det_v32_s) vs 89.8 % (det_v33_s),
  beyond 3 m 57.1 % vs 64.3 %. The rule uses recall over all instances, as fixed before the run.
* Acceptance numbers are equal or slightly higher everywhere (e.g. small classes on synth_v32_body 0.897 -> 0.905).
* Synthetic test sets only; no Gazebo check (none is needed without a switch).

## Files

`phase9b_v32_vs_v33.md`, `phase9b_v33_eval_synth_*.md` (7 sets), `phase9b_v32_eval_synth_v33_far.md`,
`phase9b_recall_by_distance_det_v3{2,3}_s_far.md`, `data/p9b_v33/` (decision.json, verdict.json, cone / far / coloured recall,
det_v33_s_results.csv = the Vast training log), `models/detector/det_v33_s.json` (ONNX metadata; the ONNX itself is gitignored).
