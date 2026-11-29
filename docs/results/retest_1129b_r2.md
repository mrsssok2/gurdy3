# Overnight 2026-11-28 (docs/results/data/retest_1129b_r2)

Run: 10:04:24 - 10:52:08 UTC (run.log); started 1 time(s). Fetch success is judged from Gazebo ground truth, NOT from the robot's reply.

## a) Mini-cone retrain (v3.2: coloured cones) and the runtime detector

Not run.

## b) Full fetch x15 (search + Nav2 + detector + wrist servo), fresh stack per try

| try | class | dist (m) | success (sim GT) | time (s) | detector | robot said | failure reason | sightings | wrist views ok / all |
|---|---|---|---|---|---|---|---|---|---|
| mini_toolbox_3 | mini_toolbox | 2.3 | yes | 1361 | det_v32_s.onnx | I picked up the yellow mini toolbox in room C and I'm holding it with  | - | 1095 | 3 / 3 |
| mini_cone_3 | mini_cone | 2.34 | yes | 1222 | det_v32_s.onnx | I picked up the brown mini cone in room C and I'm holding it with the  | - | 860 | 3 / 3 |

| class | success (sim GT) |
|---|---|
| mini_toolbox | 1/1 |
| mini_cone | 1/1 |
| **all** | **2/2** (of 2 planned) |

Robot claimed a pick that ground truth does not show: 0. 'I can't confirm I'm holding it' replies: 0 (held by ground truth in 0).

GT target pose over time (1 s samples): first disturbance (> 2 cm or > 10 deg tilt; a pick also counts):

| try | samples | first disturbance | robot pose then (x y z yaw tilt) | phase |
|---|---|---|---|---|
| mini_toolbox_3 | 1331 (sim/wall 0.38) | sim 530.494-530.764 s: moved 0.015 m, tilt 11.6 deg | [0.1786, 2.5105, 0.1064, 1.1353, 0.5] | unknown (no phase stamps cover it) |
| mini_cone_3 | 1193 (sim/wall 0.37) | sim 458.807-459.25 s: moved 0.022 m, tilt 4.2 deg | [0.8183, 2.5199, 0.1079, 1.5937, 0.4] | unknown (no phase stamps cover it) |

## Blocks, skips and failures

| event | details |
|---|---|
| - | no skipped block, no failed start |

What failed and why:

* nothing
