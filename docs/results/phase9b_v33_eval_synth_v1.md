# Phase 4 detector evaluation — det_v33_s.onnx on datasets/synth_v1/test (314 images)

| class | GT | AP50 | precision@0.35 | recall@0.35 |
|---|---|---|---|---|
| box | 55 | 0.812 | 0.804 | 0.818 |
| barrel | 94 | 0.989 | 1.000 | 0.979 |
| fire_extinguisher | 61 | 0.998 | 0.968 | 1.000 |
| traffic_cone | 90 | 0.933 | 0.977 | 0.933 |
| toolbox | 46 | 0.957 | 0.978 | 0.957 |
| mannequin | 74 | 0.931 | 0.944 | 0.919 |
| chair | 67 | 0.892 | 0.966 | 0.836 |
| small_box | 0 | nan | nan | nan |
| mini_toolbox | 0 | nan | 0.000 | nan |
| can | 0 | nan | 0.000 | nan |
| mini_cone | 0 | nan | nan | nan |
| mini_extinguisher | 0 | nan | nan | nan |
| **mAP50** | | **0.930** | | |

mAP50 over the 7 old classes with GT: 0.930
small-class detections (score >= 0.35) in images without that class: 2 in 314 images

3D centre error (camera frame, 321 true positives): median 0.066 m, mean 0.138 m, p90 0.229 m; median range 2.32 m

| provider | active | FPS (inference only) |
|---|---|---|
| cuda | CUDAExecutionProvider | 80.3 |
| cpu | CPUExecutionProvider | 24.0 |

