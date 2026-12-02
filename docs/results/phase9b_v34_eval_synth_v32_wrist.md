# Phase 4 detector evaluation — det_v34_s.onnx on datasets/synth_v32_wrist/test (432 images)

| class | GT | AP50 | precision@0.35 | recall@0.35 |
|---|---|---|---|---|
| box | 5 | 0.100 | 0.000 | 0.000 |
| barrel | 7 | 0.571 | 1.000 | 0.571 |
| fire_extinguisher | 3 | 1.000 | 1.000 | 1.000 |
| traffic_cone | 5 | 0.280 | 0.333 | 0.200 |
| toolbox | 7 | 0.333 | 0.500 | 0.429 |
| mannequin | 3 | 0.333 | nan | 0.000 |
| chair | 7 | 0.052 | 0.000 | 0.000 |
| small_box | 93 | 0.968 | 0.989 | 0.968 |
| mini_toolbox | 104 | 0.990 | 0.990 | 0.990 |
| can | 90 | 0.989 | 1.000 | 0.989 |
| mini_cone | 73 | 0.986 | 1.000 | 0.986 |
| mini_extinguisher | 104 | 0.990 | 0.981 | 0.990 |
| **mAP50** | | **0.633** | | |

mAP50 over the 7 old classes with GT: 0.381
small-class detections (score >= 0.35) in images without that class: 1 in 432 images

3D centre error (camera frame, 452 true positives): median 0.018 m, mean 0.032 m, p90 0.031 m; median range 0.34 m

| provider | active | FPS (inference only) |
|---|---|---|
| cpu | CPUExecutionProvider | 8.1 |

- cuda: CUDA provider not available (got CPUExecutionProvider), skipped
