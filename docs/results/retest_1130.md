# Overnight 2026-11-28 (docs/results/data/retest_1130)

Run: 11:28:20 - 12:01:49 UTC (run.log); started 1 time(s). Fetch success is judged from Gazebo ground truth, NOT from the robot's reply.

## a) Mini-cone retrain (v3.2: coloured cones) and the runtime detector

Not run.

## b) Full fetch x15 (search + Nav2 + detector + wrist servo), fresh stack per try

| try | class | dist (m) | success (sim GT) | time (s) | detector | robot said | failure reason | sightings | wrist views ok / all |
|---|---|---|---|---|---|---|---|---|---|
| mini_cone_3 | mini_cone | 2.34 | no | 1811 | det_v32_s.onnx | TIMEOUT after 1800s (e-stop) | timeout before any grasp attempt | 360 | 0 / 0 |

| class | success (sim GT) |
|---|---|
| mini_cone | 0/1 |
| **all** | **0/1** (of 1 planned) |

Robot claimed a pick that ground truth does not show: 0. 'I can't confirm I'm holding it' replies: 0 (held by ground truth in 0).

GT target pose over time (1 s samples): first disturbance (> 2 cm or > 10 deg tilt; a pick also counts):

| try | samples | first disturbance | robot pose then (x y z yaw tilt) | phase |
|---|---|---|---|---|
| mini_cone_3 | 1756 (sim/wall 0.19) | not disturbed before the pick | - | - |

## Blocks, skips and failures

| event | details |
|---|---|
| - | no skipped block, no failed start |

What failed and why:

* fetch mini_cone_3: timeout before any grasp attempt

Failure reasons (count): timeout before any grasp attempt x1
