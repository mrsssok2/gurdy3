# Phase 4 detector evaluation — det_v33_s.onnx on datasets/synth_v33_far/test (389 images)

| class | GT | AP50 | precision@0.35 | recall@0.35 |
|---|---|---|---|---|
| box | 39 | 0.923 | 0.814 | 0.897 |
| barrel | 37 | 0.887 | 0.970 | 0.865 |
| fire_extinguisher | 43 | 0.976 | 0.976 | 0.953 |
| traffic_cone | 43 | 0.929 | 0.974 | 0.884 |
| toolbox | 27 | 0.960 | 0.897 | 0.963 |
| mannequin | 201 | 0.937 | 0.974 | 0.915 |
| chair | 37 | 0.776 | 0.757 | 0.757 |
| small_box | 23 | 0.522 | 0.909 | 0.435 |
| mini_toolbox | 48 | 0.750 | 1.000 | 0.708 |
| can | 18 | 0.705 | 0.857 | 0.667 |
| mini_cone | 400 | 0.933 | 0.986 | 0.887 |
| mini_extinguisher | 33 | 0.813 | 1.000 | 0.727 |
| **mAP50** | | **0.842** | | |

mAP50 over the 7 old classes with GT: 0.912
small-class detections (score >= 0.35) in images without that class: 4 in 389 images

3D centre error (camera frame, 653 true positives): median 0.020 m, mean 0.100 m, p90 0.138 m; median range 2.19 m

| provider | active | FPS (inference only) |
|---|---|---|
| cuda | CUDAExecutionProvider | 132.0 |
| cpu | CPUExecutionProvider | 28.4 |

