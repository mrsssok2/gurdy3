# Overnight 2026-11-28 (docs/results/data/retest_1129b_r1)

Run: 09:23:32 - 10:04:24 UTC (run.log); started 1 time(s). Fetch success is judged from Gazebo ground truth, NOT from the robot's reply.

## a) Mini-cone retrain (v3.2: coloured cones) and the runtime detector

Not run.

## b) Full fetch x15 (search + Nav2 + detector + wrist servo), fresh stack per try

| try | class | dist (m) | success (sim GT) | time (s) | detector | robot said | failure reason | sightings | wrist views ok / all |
|---|---|---|---|---|---|---|---|---|---|
| mini_toolbox_3 | mini_toolbox | 2.3 | no | 1124 | det_v32_s.onnx | I can't get there: there is no path (no free spot next to the mini_too | no grasp attempt; robot said: I can't get there: there is no path (no  | 789 | 0 / 0 |
| mini_cone_3 | mini_cone | 2.34 | no | 1052 | det_v32_s.onnx | I don't know any orange mini cone, and I won't guess another object. | no grasp attempt; robot said: I don't know any orange mini cone, and I | 818 | 0 / 0 |

| class | success (sim GT) |
|---|---|
| mini_toolbox | 0/1 |
| mini_cone | 0/1 |
| **all** | **0/2** (of 2 planned) |

Robot claimed a pick that ground truth does not show: 0. 'I can't confirm I'm holding it' replies: 0 (held by ground truth in 0).

GT target pose over time (1 s samples): first disturbance (> 2 cm or > 10 deg tilt; a pick also counts):

| try | samples | first disturbance | robot pose then (x y z yaw tilt) | phase |
|---|---|---|---|---|
| mini_toolbox_3 | 1100 (sim/wall 0.34) | not disturbed before the pick | - | - |
| mini_cone_3 | 1029 (sim/wall 0.43) | not disturbed before the pick | - | - |

## Blocks, skips and failures

| event | details |
|---|---|
| - | no skipped block, no failed start |

What failed and why:

* fetch mini_toolbox_3: no grasp attempt; robot said: I can't get there: there is no path (no free spot next to the mini_toolbox).
* fetch mini_cone_3: no grasp attempt; robot said: I don't know any orange mini cone, and I won't guess another object.

Failure reasons (count): no grasp attempt; robot said: I can't get there: there is no path (no free spot next to th x1; no grasp attempt; robot said: I don't know any orange mini cone, and I won't guess another x1
