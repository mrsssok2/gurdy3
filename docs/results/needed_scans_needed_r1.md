# Fetch run needed_scans_needed_r1 (docs/results/data/needed_scans_needed_r1)

Run: 17:42:54 - 18:27:26 UTC (run.log); started 1 time(s). Fetch success is judged from Gazebo ground truth, NOT from the robot's reply.

## a) Mini-cone retrain (v3.2: coloured cones) and the runtime detector

Not run.

## b) Full fetch x2 (search + Nav2 + detector + wrist servo), fresh stack per try

| try | class | dist (m) | success (sim GT) | time (s) | detector | robot said | failure reason | sightings | wrist views ok / all |
|---|---|---|---|---|---|---|---|---|---|
| mini_toolbox_3 | mini_toolbox | 2.3 | no | 1343 | det_v32_s.onnx | I don't know any yellow mini toolbox, and I won't guess another object | no grasp attempt; robot said: I don't know any yellow mini toolbox, an | none | 0 / 0 |
| mini_cone_3 | mini_cone | 2.34 | no | 1057 | det_v32_s.onnx | I don't know any orange mini cone, and I won't guess another object. | no grasp attempt; robot said: I don't know any orange mini cone, and I | none | 0 / 0 |

| class | success (sim GT) |
|---|---|
| mini_toolbox | 0/1 |
| mini_cone | 0/1 |
| **all** | **0/2** (of 2 planned) |

Robot claimed a pick that ground truth does not show: 0. 'I can't confirm I'm holding it' replies: 0 (held by ground truth in 0).

Per-try limit (SIM time = FetchConfig.search_max_s + margin; wall time only as a hang guard):

| try | sim limit (s) | sim used (s) | wall (s) | sim/wall | stopped by |
|---|---|---|---|---|---|
| mini_toolbox_3 | 3000 (2400 + 600) | 518.5 | 1343 | 0.386 | the robot (it answered) |
| mini_cone_3 | 3000 (2400 + 600) | 381.4 | 1057 | 0.361 | the robot (it answered) |

GT target pose over time (1 s samples): first disturbance (> 2 cm or > 10 deg tilt; a pick also counts):

| try | samples | first disturbance | robot pose then (x y z yaw tilt) | phase |
|---|---|---|---|---|
| mini_toolbox_3 | 1311 (sim/wall 0.39) | not disturbed before the pick | - | - |
| mini_cone_3 | 1038 (sim/wall 0.36) | not disturbed before the pick | - | - |

## Blocks, skips and failures

| event | details |
|---|---|
| - | no skipped block, no failed start |

What failed and why:

* fetch mini_toolbox_3: no grasp attempt; robot said: I don't know any yellow mini toolbox, and I won't guess another object.
* fetch mini_cone_3: no grasp attempt; robot said: I don't know any orange mini cone, and I won't guess another object.

Failure reasons (count): no grasp attempt; robot said: I don't know any yellow mini toolbox, and I won't guess anot x1; no grasp attempt; robot said: I don't know any orange mini cone, and I won't guess another x1
