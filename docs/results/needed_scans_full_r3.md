# Fetch run needed_scans_full_r3 (docs/results/data/needed_scans_full_r3)

Run: 06:07:49 - 07:13:52 UTC (run.log); started 1 time(s). Fetch success is judged from Gazebo ground truth, NOT from the robot's reply.

## a) Mini-cone retrain (v3.2: coloured cones) and the runtime detector

Not run.

## b) Full fetch x2 (search + Nav2 + detector + wrist servo), fresh stack per try

| try | class | dist (m) | success (sim GT) | time (s) | detector | robot said | failure reason | sightings | wrist views ok / all |
|---|---|---|---|---|---|---|---|---|---|
| mini_toolbox_3 | mini_toolbox | 2.3 | yes | 1967 | det_v32_s.onnx | I picked up the yellow mini toolbox in room C and I'm holding it with  | - | 1124 | 5 / 5 |
| mini_cone_3 | mini_cone | 2.34 | yes | 1708 | det_v32_s.onnx | I picked up the orange mini cone in room C and I'm holding it with the | - | 1155 | 5 / 5 |

| class | success (sim GT) |
|---|---|
| mini_toolbox | 1/1 |
| mini_cone | 1/1 |
| **all** | **2/2** (of 2 planned) |

Robot claimed a pick that ground truth does not show: 0. 'I can't confirm I'm holding it' replies: 0 (held by ground truth in 0).

Per-try limit (SIM time = FetchConfig.search_max_s + margin; wall time only as a hang guard):

| try | sim limit (s) | sim used (s) | wall (s) | sim/wall | stopped by |
|---|---|---|---|---|---|
| mini_toolbox_3 | 3000 (2400 + 600) | 619.6 | 1967 | 0.315 | the robot (it answered) |
| mini_cone_3 | 3000 (2400 + 600) | 604.9 | 1708 | 0.354 | the robot (it answered) |

GT target pose over time (1 s samples): first disturbance (> 2 cm or > 10 deg tilt; a pick also counts):

| try | samples | first disturbance | robot pose then (x y z yaw tilt) | phase |
|---|---|---|---|---|
| mini_toolbox_3 | 1916 (sim/wall 0.31) | sim 634.161-634.45 s: moved 0.024 m, tilt 4.1 deg | [0.1211, 2.5703, 0.1048, 1.4707, 1.1] | after the approach (alignment / grasp / lift) |
| mini_cone_3 | 1666 (sim/wall 0.35) | sim 620.476-620.663 s: moved 0.016 m, tilt 13.9 deg | [0.7783, 2.5461, 0.1075, 1.7052, 0.7] | after the approach (alignment / grasp / lift) |

## Blocks, skips and failures

| event | details |
|---|---|
| - | no skipped block, no failed start |

What failed and why:

* nothing
