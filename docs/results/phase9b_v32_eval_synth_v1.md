# Phase 4 detector evaluation — det_v32_s.onnx on datasets/synth_v1/test (314 images)

| class | GT | AP50 | precision@0.35 | recall@0.35 |
|---|---|---|---|---|
| box | 55 | 0.795 | 0.830 | 0.800 |
| barrel | 94 | 0.989 | 1.000 | 0.979 |
| fire_extinguisher | 61 | 1.000 | 0.968 | 1.000 |
| traffic_cone | 90 | 0.943 | 0.955 | 0.933 |
| toolbox | 46 | 0.955 | 0.935 | 0.935 |
| mannequin | 74 | 0.957 | 0.945 | 0.932 |
| chair | 67 | 0.865 | 0.966 | 0.836 |
| small_box | 0 | nan | 0.000 | nan |
| mini_toolbox | 0 | nan | 0.000 | nan |
| can | 0 | nan | 0.000 | nan |
| mini_cone | 0 | nan | nan | nan |
| mini_extinguisher | 0 | nan | nan | nan |
| **mAP50** | | **0.929** | | |

mAP50 over the 7 old classes with GT: 0.929
small-class detections (score >= 0.35) in images without that class: 4 in 314 images

3D centre error (camera frame, 323 true positives): median 0.067 m, mean 0.142 m, p90 0.236 m; median range 2.32 m

| provider | active | FPS (inference only) |
|---|---|---|
| cuda | CUDAExecutionProvider | 159.0 |
| cpu | CPUExecutionProvider | 34.9 |

