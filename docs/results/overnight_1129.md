# Overnight 2026-11-29: fetch retest + first VLN Gazebo dev run + VLM GPU eval

Output `docs/results/data/overnight_1129`. No training in this run. Fetch success = Gazebo ground truth. VLN = 3 DEV episodes (never a held-out result).

## Blocks

| block | runs | last rc | wall (min, all runs) | outcome |
|---|---|---|---|---|
| fetch | 1 | 0 | 97 | ran |
| vln | 3 | 126 | 0 | SKIPPED: 3 failed starts |
| vlm | 3 | 126 | 0 | SKIPPED: 3 failed starts |

Ollama after the final unload: no model loaded.

## a) Fetch retest: mini_toolbox_1/2/3 + mini_cone_1/2/3 (GT pose track on)

| try | class | dist (m) | success (sim GT) | time (s) | detector | robot said | failure reason | sightings | wrist views ok / all |
|---|---|---|---|---|---|---|---|---|---|
| mini_toolbox_1 | mini_toolbox | 1.03 | yes | 247 | det_v32_s.onnx | I picked up the yellow mini toolbox in room A and I'm holding it with  | - | 233 | 4 / 4 |
| mini_toolbox_2 | mini_toolbox | 1.8 | yes | 243 | det_v32_s.onnx | I picked up the yellow mini toolbox in room A and I'm holding it with  | - | 271 | 5 / 5 |
| mini_toolbox_3 | mini_toolbox | 2.3 | yes | 1625 | det_v32_s.onnx | I picked up the yellow mini toolbox in room C and I'm holding it with  | - | 995 | 4 / 4 |
| mini_cone_1 | mini_cone | 1.17 | yes | 857 | det_v32_s.onnx | I picked up the orange mini cone in room A and I'm holding it with the | - | 554 | 4 / 4 |
| mini_cone_2 | mini_cone | 1.65 | yes | 499 | det_v32_s.onnx | I picked up the brown mini cone in room A and I'm holding it with the  | - | 335 | 4 / 4 |
| mini_cone_3 | mini_cone | 2.34 | no | 1421 | det_v32_s.onnx | I don't know any orange mini cone, and I won't guess another object. | no grasp attempt; robot said: I don't know any orange mini cone, and I | 890 | 0 / 0 |

| class | success (sim GT) |
|---|---|
| mini_toolbox | 3/3 |
| mini_cone | 2/3 |
| **all** | **5/6** (of 6 planned) |

Robot claimed a pick that ground truth does not show: 0. 'I can't confirm I'm holding it' replies: 0 (held by ground truth in 0).

GT target pose over time (1 s samples): first disturbance (> 2 cm or > 10 deg tilt; a pick also counts):

| try | samples | first disturbance | robot pose then (x y z yaw tilt) | phase |
|---|---|---|---|---|
| mini_toolbox_1 | 250 (sim/wall 0.35) | sim 105.579-105.956 s: moved 0.032 m, tilt 6.8 deg | [0.4252, 0.6472, 0.1056, -1.9873, 0.8] | after the approach (alignment / grasp / lift) |
| mini_toolbox_2 | 250 (sim/wall 0.29) | sim 87.472-87.761 s: moved 0.02 m, tilt 4.1 deg | [1.5109, 0.1382, 0.1085, 3.0901, 0.6] | after the approach (alignment / grasp / lift) |
| mini_toolbox_3 | 1586 (sim/wall 0.34) | sim 563.451-563.753 s: moved 0.022 m, tilt 8.7 deg | [0.1773, 2.5399, 0.1036, 1.156, 0.8] | after the approach (alignment / grasp / lift) |
| mini_cone_1 | 841 (sim/wall 0.34) | sim 305.686-306.058 s: moved 0.012 m, tilt 16.2 deg | [0.8894, -0.8298, 0.1072, 0.5109, 0.6] | after the approach (alignment / grasp / lift) |
| mini_cone_2 | 493 (sim/wall 0.33) | sim 176.98-177.319 s: moved 0.025 m, tilt 11.3 deg | [-0.2206, -1.3036, 0.107, 1.1025, 0.5] | after the approach (alignment / grasp / lift) |
| mini_cone_3 | 1388 (sim/wall 0.33) | not disturbed before the pick | - | - |

## b) VLN Gazebo dev run (3 DEV episodes, keyword planner, graded from GT)

No VLN results.

## c) VLM GPU eval (describe_view candidates)

No VLM results. Last log lines: timeout: failed to execute process: Permission denied (os error 13)

## System monitor (10 s, fsync'd)

568 samples 2026-11-29T13:12:01Z .. 2026-11-29T14:52:29Z: WSL available min 2033 MB, swap max 721 MB, Windows free min 58 MB, GPU temperature max 59.3 C, power max 17.17 W, VRAM max 907.0 MB, AC offline samples 106, collector errors 0.

