# Overnight 2026-11-28 (docs/results/data/retest_1130b)

Run: 13:20:18 - 13:40:08 UTC (run.log); started 1 time(s). Fetch success is judged from Gazebo ground truth, NOT from the robot's reply.

## a) Mini-cone retrain (v3.2: coloured cones) and the runtime detector

Not run.

## b) Full fetch x15 (search + Nav2 + detector + wrist servo), fresh stack per try

| try | class | dist (m) | success (sim GT) | time (s) | detector | robot said | failure reason | sightings | wrist views ok / all |
|---|---|---|---|---|---|---|---|---|---|
| mini_cone_3 | mini_cone | 2.34 | yes | 1055 | det_v32_s.onnx | I picked up the orange mini cone in room C and I'm holding it with the | - | 1022 | 4 / 4 |

| class | success (sim GT) |
|---|---|
| mini_cone | 1/1 |
| **all** | **1/1** (of 1 planned) |

Robot claimed a pick that ground truth does not show: 0. 'I can't confirm I'm holding it' replies: 0 (held by ground truth in 0).

Per-try limit (SIM time = FetchConfig.search_max_s + margin; wall time only as a hang guard):

| try | sim limit (s) | sim used (s) | wall (s) | sim/wall | stopped by |
|---|---|---|---|---|---|
| mini_cone_3 | 3000 (2400 + 600) | 474.6 | 1055 | 0.45 | the robot (it answered) |

GT target pose over time (1 s samples): first disturbance (> 2 cm or > 10 deg tilt; a pick also counts):

| try | samples | first disturbance | robot pose then (x y z yaw tilt) | phase |
|---|---|---|---|---|
| mini_cone_3 | 1034 (sim/wall 0.45) | sim 483.787-484.26 s: moved 0.021 m, tilt 9.0 deg | [0.9484, 2.5012, 0.1082, 1.1546, 0.5] | after the approach (alignment / grasp / lift) |

## Blocks, skips and failures

| event | details |
|---|---|
| - | no skipped block, no failed start |

What failed and why:

* nothing
