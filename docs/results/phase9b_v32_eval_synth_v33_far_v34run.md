# Phase 4 detector evaluation — det_v32_s.onnx on datasets/synth_v33_far/test (389 images)

| class | GT | AP50 | precision@0.35 | recall@0.35 |
|---|---|---|---|---|
| box | 39 | 0.887 | 0.941 | 0.821 |
| barrel | 37 | 0.914 | 0.969 | 0.838 |
| fire_extinguisher | 43 | 0.975 | 0.976 | 0.953 |
| traffic_cone | 43 | 0.928 | 0.952 | 0.930 |
| toolbox | 27 | 0.956 | 0.897 | 0.963 |
| mannequin | 201 | 0.939 | 0.969 | 0.925 |
| chair | 37 | 0.756 | 0.682 | 0.811 |
| small_box | 23 | 0.481 | 0.692 | 0.391 |
| mini_toolbox | 48 | 0.744 | 1.000 | 0.667 |
| can | 18 | 0.654 | 0.917 | 0.611 |
| mini_cone | 400 | 0.906 | 0.991 | 0.868 |
| mini_extinguisher | 33 | 0.846 | 1.000 | 0.727 |
| **mAP50** | | **0.832** | | |

mAP50 over the 7 old classes with GT: 0.908
small-class detections (score >= 0.35) in images without that class: 5 in 389 images

3D centre error (camera frame, 643 true positives): median 0.020 m, mean 0.107 m, p90 0.154 m; median range 2.18 m

| provider | active | FPS (inference only) |
|---|---|---|
| cpu | CPUExecutionProvider | 29.7 |

- cuda: CUDA provider not available (got CPUExecutionProvider), skipped
