# Fetch run needed_scans_needed_r3 (docs/results/data/needed_scans_needed_r3)

Run: 07:20:15 - 08:00:40 UTC (run.log); started 1 time(s). Fetch success is judged from Gazebo ground truth, NOT from the robot's reply.

## a) Mini-cone retrain (v3.2: coloured cones) and the runtime detector

Not run.

## b) Full fetch x2 (search + Nav2 + detector + wrist servo), fresh stack per try

| try | class | dist (m) | success (sim GT) | time (s) | detector | robot said | failure reason | sightings | wrist views ok / all |
|---|---|---|---|---|---|---|---|---|---|
| mini_toolbox_3 | mini_toolbox | 2.3 | yes | 1011 | det_v32_s.onnx | I picked up the yellow mini toolbox in room C and I'm holding it with  | - | 845 | 4 / 4 |
| mini_cone_3 | mini_cone | 2.34 | yes | 1132 | det_v32_s.onnx | I picked up the orange mini cone in room C and I'm holding it with the | - | 759 | 3 / 3 |

| class | success (sim GT) |
|---|---|
| mini_toolbox | 1/1 |
| mini_cone | 1/1 |
| **all** | **2/2** (of 2 planned) |

Robot claimed a pick that ground truth does not show: 0. 'I can't confirm I'm holding it' replies: 0 (held by ground truth in 0).

Per-try limit (SIM time = FetchConfig.search_max_s + margin; wall time only as a hang guard):

| try | sim limit (s) | sim used (s) | wall (s) | sim/wall | stopped by |
|---|---|---|---|---|---|
| mini_toolbox_3 | 3000 (2400 + 600) | 415.0 | 1011 | 0.41 | the robot (it answered) |
| mini_cone_3 | 3000 (2400 + 600) | 415.7 | 1132 | 0.367 | the robot (it answered) |

GT target pose over time (1 s samples): first disturbance (> 2 cm or > 10 deg tilt; a pick also counts):

| try | samples | first disturbance | robot pose then (x y z yaw tilt) | phase |
|---|---|---|---|---|
| mini_toolbox_3 | 992 (sim/wall 0.41) | sim 430.496-430.962 s: moved 0.031 m, tilt 11.7 deg | [0.1966, 2.5322, 0.107, 1.1579, 0.4] | after the approach (alignment / grasp / lift) |
| mini_cone_3 | 1108 (sim/wall 0.37) | sim 419.23-419.667 s: moved 0.021 m, tilt 6.3 deg | [0.7748, 2.5383, 0.1086, 1.5496, 0.5] | after the approach (alignment / grasp / lift) |

## Blocks, skips and failures

| event | details |
|---|---|
| - | no skipped block, no failed start |

What failed and why:

* nothing
