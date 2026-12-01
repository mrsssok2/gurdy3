# Phase 4 detector evaluation — det_v33_s.onnx on datasets/synth_v2/test (342 images)

| class | GT | AP50 | precision@0.35 | recall@0.35 |
|---|---|---|---|---|
| box | 31 | 0.452 | 0.484 | 0.484 |
| barrel | 63 | 0.951 | 0.983 | 0.921 |
| fire_extinguisher | 48 | 0.999 | 0.980 | 1.000 |
| traffic_cone | 31 | 0.998 | 0.938 | 0.968 |
| toolbox | 37 | 0.919 | 1.000 | 0.919 |
| mannequin | 217 | 0.948 | 0.945 | 0.945 |
| chair | 52 | 0.894 | 0.935 | 0.827 |
| small_box | 0 | nan | nan | nan |
| mini_toolbox | 0 | nan | nan | nan |
| can | 0 | nan | nan | nan |
| mini_cone | 0 | nan | 0.000 | nan |
| mini_extinguisher | 0 | nan | 0.000 | nan |
| **mAP50** | | **0.880** | | |

mAP50 over the 7 old classes with GT: 0.880
small-class detections (score >= 0.35) in images without that class: 2 in 342 images

3D centre error (camera frame, 202 true positives): median 0.082 m, mean 0.280 m, p90 0.404 m; median range 2.65 m

| provider | active | FPS (inference only) |
|---|---|---|
| cuda | CUDAExecutionProvider | 112.4 |
| cpu | CPUExecutionProvider | 24.2 |

