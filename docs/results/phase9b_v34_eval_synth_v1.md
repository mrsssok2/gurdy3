# Phase 4 detector evaluation — det_v34_s.onnx on datasets/synth_v1/test (314 images)

| class | GT | AP50 | precision@0.35 | recall@0.35 |
|---|---|---|---|---|
| box | 55 | 0.808 | 0.766 | 0.891 |
| barrel | 94 | 0.989 | 0.989 | 0.968 |
| fire_extinguisher | 61 | 1.000 | 0.984 | 1.000 |
| traffic_cone | 90 | 0.951 | 0.944 | 0.933 |
| toolbox | 46 | 0.976 | 0.938 | 0.978 |
| mannequin | 74 | 0.972 | 0.986 | 0.973 |
| chair | 67 | 0.903 | 0.935 | 0.866 |
| small_box | 0 | nan | 0.000 | nan |
| mini_toolbox | 0 | nan | 0.000 | nan |
| can | 0 | nan | nan | nan |
| mini_cone | 0 | nan | nan | nan |
| mini_extinguisher | 0 | nan | nan | nan |
| **mAP50** | | **0.943** | | |

mAP50 over the 7 old classes with GT: 0.943
small-class detections (score >= 0.35) in images without that class: 2 in 314 images

3D centre error (camera frame, 327 true positives): median 0.069 m, mean 0.155 m, p90 0.252 m; median range 2.34 m

| provider | active | FPS (inference only) |
|---|---|---|
| cpu | CPUExecutionProvider | 8.1 |

- cuda: CUDA provider not available (got CPUExecutionProvider), skipped
