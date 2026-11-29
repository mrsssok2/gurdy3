# Overnight 2026-11-28 (docs/results/data/overnight_1128)

Run: 18:24:57 - 06:15:14 UTC (run.log); started 3 time(s) (RESUMED after an interruption: finished units were skipped). Fetch success is judged from Gazebo ground truth, NOT from the robot's reply.

## a) Mini-cone retrain (v3.2: coloured cones) and the runtime detector

| stage | exit code | wall (min) |
|---|---|---|
| make | 0 | 0 |
| render | 0 | 66 |
| make | 0 | 0 |
| render | 0 | 0 |
| make | 0 | 0 |
| render | 0 | 0 |
| train | 0 | 9 |
| eval | 0 | 3 |
| report | 0 | 0 |
| decide | 0 | 0 |

det_v32_s: 40 epochs, best epoch 33: val mAP50 0.951, mAP50-95 0.873.

| mini-cone recall (all instances, conf 0.35) | value |
|---|---|
| det_v31_s on WHITE cones (v3.1 test sets) = reference | 81.5 % |
| det_v31_s on COLOURED cones (v3.2 test sets) | 16.9 % |
| det_v32_s on COLOURED cones (v3.2 test sets) | 80.0 % |

**Acceptance, det_v31_s vs det_v32_s (scripts/p9b_report.py)**

| check | target | det_v2_s | det_v31_s | det_v32_s |
|---|---|---|---|---|
| old classes mAP50, synth_v1 test | >= det_v2_s - 0.01 | 0.922 | 0.928 PASS | 0.929 PASS |
| old classes mAP50, synth_v2 test | >= det_v2_s - 0.01 | 0.871 | 0.863 PASS | 0.876 PASS |
| small classes mAP50, synth_v3_wrist test | >= 0.80 | - | 0.988 PASS | 0.988 PASS |
| small classes mAP50, synth_v3_body test | >= 0.70 | - | 0.970 PASS | 0.969 PASS |
| small classes mAP50, synth_v31_wrist test | >= 0.80 | - | 0.984 PASS | -  |
| small classes mAP50, synth_v31_body test | >= 0.70 | - | 0.904 PASS | -  |
| small classes mAP50, synth_v32_wrist test | >= 0.80 | - | 0.881 PASS | 0.987 PASS |
| small classes mAP50, synth_v32_body test | >= 0.70 | - | 0.725 PASS | 0.897 PASS |
| **acceptance (old + v3 sets)** | | | **PASS** | **PASS** |

Per small class, synth_v3_body test (AP50): det_v31_s: small_box 0.933, mini_toolbox 0.991, can 0.964, mini_cone 0.982, mini_extinguisher 0.979; det_v32_s: small_box 0.937, mini_toolbox 0.985, can 0.963, mini_cone 0.973, mini_extinguisher 0.987
Per small class, synth_v3_wrist test (AP50): det_v31_s: small_box 0.978, mini_toolbox 0.990, can 1.000, mini_cone 0.972, mini_extinguisher 1.000; det_v32_s: small_box 0.978, mini_toolbox 0.990, can 1.000, mini_cone 0.972, mini_extinguisher 1.000

**Decision: runtime detector = `det_v32_s`** (SWITCHED: acceptance PASS and coloured-cone recall 80.0 % >= needed 73.4 %)

Runtime default before / after the block: `det_v31_s.onnx` -> `det_v32_s.onnx` (rollback: `detector_model:=det_v31_s.onnx`).

## b) Full fetch x15 (search + Nav2 + detector + wrist servo), fresh stack per try

| try | class | dist (m) | success (sim GT) | time (s) | detector | robot said | failure reason | sightings | wrist views ok / all |
|---|---|---|---|---|---|---|---|---|---|
| small_box_1 | small_box | 1.06 | no | 1 | det_v32_s.onnx | I don't know any red cube, and I won't guess another object. | no grasp attempt; robot said: I don't know any red cube, and I won't g | 104 | 0 / 0 |
| small_box_2 | small_box | 1.91 | yes | 301 | det_v32_s.onnx | I picked up the red cube in room A and I'm holding it with the arm fol | - | 299 | 3 / 3 |
| small_box_3 | small_box | 2.22 | yes | 205 | det_v32_s.onnx | I picked up the red cube in room A and I'm holding it with the arm fol | - | 305 | 3 / 3 |
| mini_toolbox_1 | mini_toolbox | 1.03 | no | 887 | det_v32_s.onnx | I don't know any yellow mini toolbox, and I won't guess another object | no grasp attempt; robot said: I don't know any yellow mini toolbox, an | 1050 | 0 / 0 |
| mini_toolbox_2 | mini_toolbox | 1.8 | no | 166 | det_v32_s.onnx | I found the yellow mini toolbox but I couldn't line my gripper up with | no grasp attempt; robot said: I found the yellow mini toolbox but I co | 428 | 0 / 0 |
| mini_toolbox_3 | mini_toolbox | 2.3 | yes | 1388 | det_v32_s.onnx | I picked up the yellow mini toolbox in room C and I'm holding it with  | - | 997 | 6 / 6 |
| can_1 | can | 1.2 | yes | 155 | det_v32_s.onnx | I picked up the blue can in room A and I'm holding it with the arm fol | - | 170 | 4 / 4 |
| can_2 | can | 1.7 | yes | 234 | det_v32_s.onnx | I picked up the blue can in room A and I'm holding it with the arm fol | - | 176 | 3 / 3 |
| can_3 | can | 2.4 | yes | 578 | det_v32_s.onnx | I picked up the blue can in room B and I'm holding it with the arm fol | - | 564 | 3 / 3 |
| mini_cone_1 | mini_cone | 1.17 | no | 1811 | det_v32_s.onnx | TIMEOUT after 1800s (e-stop) | timeout before any grasp attempt | 1177 | 0 / 0 |
| mini_cone_2 | mini_cone | 1.65 | yes | 488 | det_v32_s.onnx | I picked up the orange mini cone in room A and I'm holding it with the | - | 355 | 3 / 3 |
| mini_cone_3 | mini_cone | 2.34 | no | 0 | det_v32_s.onnx | I don't know any orange mini cone, and I won't guess another object. | no grasp attempt; robot said: I don't know any orange mini cone, and I | 26 | 0 / 0 |
| mini_extinguisher_1 | mini_extinguisher | 1.3 | yes | 142 | det_v32_s.onnx | I picked up the red mini extinguisher in room A and I'm holding it wit | - | 293 | 4 / 4 |
| mini_extinguisher_2 | mini_extinguisher | 1.65 | yes | 262 | det_v32_s.onnx | I picked up the red mini extinguisher in room A and I'm holding it wit | - | 214 | 6 / 6 |
| mini_extinguisher_3 | mini_extinguisher | 2.4 | yes | 472 | det_v32_s.onnx | I picked up the red mini extinguisher in room B and I'm holding it wit | - | 349 | 3 / 3 |

| class | success (sim GT) |
|---|---|
| small_box | 2/3 |
| mini_toolbox | 1/3 |
| can | 3/3 |
| mini_cone | 1/3 |
| mini_extinguisher | 3/3 |
| **all** | **10/15** (of 15 planned) |

Robot claimed a pick that ground truth does not show: 0. 'I can't confirm I'm holding it' replies: 0 (held by ground truth in 0).

## Blocks, skips and failures

| event | details |
|---|---|
| - | no skipped block, no failed start |

What failed and why:

* fetch small_box_1: no grasp attempt; robot said: I don't know any red cube, and I won't guess another object.
* fetch mini_toolbox_1: no grasp attempt; robot said: I don't know any yellow mini toolbox, and I won't guess another object.
* fetch mini_toolbox_2: no grasp attempt; robot said: I found the yellow mini toolbox but I couldn't line my gripper up with it (residual 13 cm after 3 tries). Can you move i
* fetch mini_cone_1: timeout before any grasp attempt
* fetch mini_cone_3: no grasp attempt; robot said: I don't know any orange mini cone, and I won't guess another object.

Failure reasons (count): no grasp attempt; robot said: I don't know any red cube, and I won't guess another object. x1; no grasp attempt; robot said: I don't know any yellow mini toolbox, and I won't guess anot x1; no grasp attempt; robot said: I found the yellow mini toolbox but I couldn't line my gripp x1; timeout before any grasp attempt x1; no grasp attempt; robot said: I don't know any orange mini cone, and I won't guess another x1
