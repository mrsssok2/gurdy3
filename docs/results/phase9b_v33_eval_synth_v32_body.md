# Phase 4 detector evaluation — det_v33_s.onnx on datasets/synth_v32_body/test (576 images)

| class | GT | AP50 | precision@0.35 | recall@0.35 |
|---|---|---|---|---|
| box | 61 | 0.603 | 0.714 | 0.574 |
| barrel | 36 | 0.966 | 0.941 | 0.889 |
| fire_extinguisher | 53 | 0.980 | 0.963 | 0.981 |
| traffic_cone | 66 | 0.955 | 1.000 | 0.955 |
| toolbox | 63 | 0.965 | 0.983 | 0.905 |
| mannequin | 194 | 0.904 | 0.925 | 0.887 |
| chair | 72 | 0.890 | 0.884 | 0.847 |
| small_box | 117 | 0.835 | 0.979 | 0.795 |
| mini_toolbox | 180 | 0.904 | 0.970 | 0.883 |
| can | 183 | 0.910 | 0.976 | 0.874 |
| mini_cone | 152 | 0.946 | 0.966 | 0.928 |
| mini_extinguisher | 123 | 0.932 | 0.942 | 0.919 |
| **mAP50** | | **0.899** | | |

mAP50 over the 7 old classes with GT: 0.894
small-class detections (score >= 0.35) in images without that class: 14 in 576 images

3D centre error (camera frame, 954 true positives): median 0.017 m, mean 0.093 m, p90 0.146 m; median range 1.56 m

| provider | active | FPS (inference only) |
|---|---|---|
| cuda | CUDAExecutionProvider | 123.2 |
| cpu | CPUExecutionProvider | 29.1 |

