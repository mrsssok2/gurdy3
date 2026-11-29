# Phase 4 detector evaluation — det_v32_s.onnx on datasets/synth_v2/test (342 images)

| class | GT | AP50 | precision@0.35 | recall@0.35 |
|---|---|---|---|---|
| box | 31 | 0.494 | 0.552 | 0.516 |
| barrel | 63 | 0.951 | 0.983 | 0.937 |
| fire_extinguisher | 48 | 0.998 | 0.960 | 1.000 |
| traffic_cone | 31 | 0.964 | 0.906 | 0.935 |
| toolbox | 37 | 0.919 | 1.000 | 0.919 |
| mannequin | 217 | 0.945 | 0.919 | 0.940 |
| chair | 52 | 0.864 | 0.880 | 0.846 |
| small_box | 0 | nan | nan | nan |
| mini_toolbox | 0 | nan | nan | nan |
| can | 0 | nan | nan | nan |
| mini_cone | 0 | nan | nan | nan |
| mini_extinguisher | 0 | nan | 0.000 | nan |
| **mAP50** | | **0.876** | | |

mAP50 over the 7 old classes with GT: 0.876
small-class detections (score >= 0.35) in images without that class: 1 in 342 images

3D centre error (camera frame, 206 true positives): median 0.084 m, mean 0.286 m, p90 0.430 m; median range 2.65 m

| provider | active | FPS (inference only) |
|---|---|---|
| cuda | CUDAExecutionProvider | 167.0 |
| cpu | CPUExecutionProvider | 36.7 |

