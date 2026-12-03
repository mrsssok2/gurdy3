# Phase 9b v3.4 (far mini cones, 2x input): RESULT, 2026-12-02 (plan + rule: `phase9b_v34_plan.md`, fixed before the run)

det_v34_s was trained on Vast and evaluated there:
- results tar sha256 6e77356a…7910, checked by `unpack`;
- training was 40 epochs from det_v33_s at imgsz 640 and took 2178 s (36 min), from `det_v34_s_results.csv`;
- the ONNX input is 512x640.

The comparison model det_v32_s (the runtime detector) was scored by the same box run.

## Pre-registered rule: **NOT ADOPTED**, because (b) fails. The runtime detector stays det_v32_s; nothing was switched (no APPLY).

| check | rule | det_v32_s | det_v34_s | result |
|---|---|---|---|---|
| (a) acceptance (`phase9b_v32_vs_v34.md`) | old classes >= det_v2_s - 0.01; small classes >= 0.80 wrist / 0.70 body | PASS | old 0.943 / 0.889 (det_v2_s 0.922 / 0.871); small 0.954-0.989 | **PASS** |
| (b) far mini-cone recall, synth_v33_far test, all instances | >= det_v32_s + 0.10 = 0.844 | 0.744 (346 / 465) | **0.817** (380 / 465) | **FAIL** (+0.073) |
| (c) coloured mini-cone recall, synth_v32 body + wrist test | >= det_v32_s - 0.02 = 0.780 | 0.800 (208 / 260) | 0.831 (216 / 260) | PASS |
| (d) laptop RTX 4050 latency, CUDA provider (300 frames, 2026-12-03 01:02 UTC, under the lock) | median <= 25 ms, p95 <= 40 ms | 5.2 / 10.0 ms (256x320) | 10.3 / 14.0 ms (512x640) | PASS |

`scripts/p9b_v34_vast.sh decide` (2026-12-03, no APPLY) -> `data/p9b_v34/decision.json`: `"switch": false`, the only reason is (b).
Runtime detector unchanged (`detector_node.py` DEFAULT_MODEL det_v32_s.onnx). The 2x input costs about 2x latency on the laptop
(median 5.2 -> 10.3 ms), within the budget.

## Far mini cones by distance (synth_v33_far test; `cone_far_det_v3{2,4}_s.md`)

| distance | instances | det_v32_s recall all / labelled | det_v34_s recall all / labelled |
|---|---|---|---|
| < 1 m | 77 | 97.4 / 97.4 % | 97.4 / 97.4 % |
| 1-2 m | 139 | 89.9 / 98.4 % | 90.6 / 99.2 % |
| 2-3 m | 139 | 76.3 / 88.3 % | 83.5 / 96.7 % |
| > 3 m | 110 | 36.4 / 57.1 % | **57.3 / 90.0 %** |
| all | 465 | 74.4 / 87.8 % | 81.7 / 96.4 % |

## What this shows

The 2x input helps exactly where it was aimed:
- Beyond 3 m, recall on labelled cones goes from 57 % to 90 %, and recall on all cones from 36 % to 57 %.
- On labelled cones overall, recall is 96.4 %.

The absolute target was not reachable by much, though:
- 42 of the 465 cones are unlabelled because they are too small, and both models get 0 % on them. That caps the best possible
  "recall all" at about 0.91 (noted in the plan).
- A further 29 cones are unlabelled as occluded or cut off.
- The gain was +0.073 of the needed +0.10.

The rule is not re-scored and not changed after the fact. A next step would need a new plan with its rule fixed before the run,
for example a different far-cone measure for labelled instances only. That would be a new claim, not this one.

Missing for adoption, even if (b) had passed: a Gazebo fetch check (only if the user decides).
