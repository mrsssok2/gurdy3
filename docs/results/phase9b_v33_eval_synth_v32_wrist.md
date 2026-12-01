# Phase 4 detector evaluation — det_v33_s.onnx on datasets/synth_v32_wrist/test (432 images)

| class | GT | AP50 | precision@0.35 | recall@0.35 |
|---|---|---|---|---|
| box | 5 | 0.000 | 0.000 | 0.000 |
| barrel | 7 | 0.714 | 1.000 | 0.571 |
| fire_extinguisher | 3 | 1.000 | 1.000 | 1.000 |
| traffic_cone | 5 | 0.600 | 1.000 | 0.600 |
| toolbox | 7 | 0.492 | 0.750 | 0.429 |
| mannequin | 3 | 0.333 | 1.000 | 0.333 |
| chair | 7 | 0.020 | 0.000 | 0.000 |
| small_box | 93 | 0.978 | 0.989 | 0.978 |
| mini_toolbox | 104 | 0.990 | 1.000 | 0.990 |
| can | 90 | 0.989 | 1.000 | 0.978 |
| mini_cone | 73 | 0.986 | 1.000 | 0.973 |
| mini_extinguisher | 104 | 0.990 | 0.981 | 0.990 |
| **mAP50** | | **0.675** | | |

mAP50 over the 7 old classes with GT: 0.451
small-class detections (score >= 0.35) in images without that class: 1 in 432 images

3D centre error (camera frame, 453 true positives): median 0.018 m, mean 0.032 m, p90 0.031 m; median range 0.34 m

| provider | active | FPS (inference only) |
|---|---|---|
| cuda | CUDAExecutionProvider | 154.3 |
| cpu | CPUExecutionProvider | 31.9 |

