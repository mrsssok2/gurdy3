# Phase 4 detector evaluation — det_v34_s.onnx on datasets/synth_v2/test (342 images)

| class | GT | AP50 | precision@0.35 | recall@0.35 |
|---|---|---|---|---|
| box | 31 | 0.553 | 0.452 | 0.613 |
| barrel | 63 | 0.921 | 0.983 | 0.921 |
| fire_extinguisher | 48 | 0.999 | 0.941 | 1.000 |
| traffic_cone | 31 | 0.993 | 0.833 | 0.968 |
| toolbox | 37 | 0.914 | 0.943 | 0.892 |
| mannequin | 217 | 0.945 | 0.919 | 0.935 |
| chair | 52 | 0.896 | 0.917 | 0.846 |
| small_box | 0 | nan | nan | nan |
| mini_toolbox | 0 | nan | 0.000 | nan |
| can | 0 | nan | nan | nan |
| mini_cone | 0 | nan | nan | nan |
| mini_extinguisher | 0 | nan | nan | nan |
| **mAP50** | | **0.889** | | |

mAP50 over the 7 old classes with GT: 0.889
small-class detections (score >= 0.35) in images without that class: 1 in 342 images

3D centre error (camera frame, 207 true positives): median 0.084 m, mean 0.301 m, p90 0.703 m; median range 2.72 m

| provider | active | FPS (inference only) |
|---|---|---|
| cpu | CPUExecutionProvider | 8.0 |

- cuda: CUDA provider not available (got CPUExecutionProvider), skipped
