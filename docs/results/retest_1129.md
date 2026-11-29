# Overnight 2026-11-28 (docs/results/data/retest_1129)

Run: 06:52:00 - 08:05:03 UTC (run.log); started 1 time(s). Fetch success is judged from Gazebo ground truth, NOT from the robot's reply.

## a) Mini-cone retrain (v3.2: coloured cones) and the runtime detector

Not run.

## b) Full fetch x15 (search + Nav2 + detector + wrist servo), fresh stack per try

| try | class | dist (m) | success (sim GT) | time (s) | detector | robot said | failure reason | sightings | wrist views ok / all |
|---|---|---|---|---|---|---|---|---|---|
| small_box_1 | small_box | 1.06 | yes | 450 | det_v32_s.onnx | I picked up the red cube in room A and I'm holding it with the arm fol | - | 226 | 4 / 4 |
| mini_toolbox_1 | mini_toolbox | 1.03 | yes | 225 | det_v32_s.onnx | I picked up the yellow mini toolbox in room A and I'm holding it with  | - | 212 | 4 / 4 |
| mini_toolbox_2 | mini_toolbox | 1.8 | yes | 289 | det_v32_s.onnx | I picked up the yellow mini toolbox in room A and I'm holding it with  | - | 414 | 4 / 4 |
| mini_toolbox_3 | mini_toolbox | 2.3 | no | 896 | det_v32_s.onnx | I found the yellow mini toolbox but I couldn't line my gripper up with | no grasp attempt; robot said: I found the yellow mini toolbox but I co | 948 | 0 / 0 |
| mini_cone_1 | mini_cone | 1.17 | yes | 833 | det_v32_s.onnx | I picked up the orange mini cone in room A and I'm holding it with the | - | 949 | 3 / 3 |
| mini_cone_3 | mini_cone | 2.34 | no | 921 | det_v32_s.onnx | I don't know any orange mini cone, and I won't guess another object. | no grasp attempt; robot said: I don't know any orange mini cone, and I | 910 | 0 / 0 |

| class | success (sim GT) |
|---|---|
| small_box | 1/1 |
| mini_toolbox | 2/3 |
| mini_cone | 1/2 |
| **all** | **4/6** (of 6 planned) |

Robot claimed a pick that ground truth does not show: 0. 'I can't confirm I'm holding it' replies: 0 (held by ground truth in 0).

## Blocks, skips and failures

| event | details |
|---|---|
| - | no skipped block, no failed start |

What failed and why:

* fetch mini_toolbox_3: no grasp attempt; robot said: I found the yellow mini toolbox but I couldn't line my gripper up with it (my wrist camera and my map disagreed about wh
* fetch mini_cone_3: no grasp attempt; robot said: I don't know any orange mini cone, and I won't guess another object.

Failure reasons (count): no grasp attempt; robot said: I found the yellow mini toolbox but I couldn't line my gripp x1; no grasp attempt; robot said: I don't know any orange mini cone, and I won't guess another x1
