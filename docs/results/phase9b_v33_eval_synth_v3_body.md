# Phase 4 detector evaluation — det_v33_s.onnx on datasets/synth_v3_body/test (565 images)

| class | GT | AP50 | precision@0.35 | recall@0.35 |
|---|---|---|---|---|
| box | 61 | 0.601 | 0.714 | 0.574 |
| barrel | 36 | 0.966 | 0.941 | 0.889 |
| fire_extinguisher | 53 | 0.980 | 0.963 | 0.981 |
| traffic_cone | 66 | 0.955 | 1.000 | 0.955 |
| toolbox | 63 | 0.965 | 0.983 | 0.905 |
| mannequin | 194 | 0.904 | 0.920 | 0.887 |
| chair | 72 | 0.888 | 0.859 | 0.847 |
| small_box | 78 | 0.936 | 0.831 | 0.949 |
| mini_toolbox | 153 | 0.984 | 0.915 | 0.980 |
| can | 149 | 0.969 | 0.890 | 0.973 |
| mini_cone | 135 | 0.974 | 0.917 | 0.978 |
| mini_extinguisher | 104 | 0.986 | 0.849 | 0.971 |
| **mAP50** | | **0.926** | | |

mAP50 over the 7 old classes with GT: 0.894
small-class detections (score >= 0.35) in images without that class: 60 in 565 images

3D centre error (camera frame, 946 true positives): median 0.017 m, mean 0.094 m, p90 0.148 m; median range 1.54 m

| provider | active | FPS (inference only) |
|---|---|---|
| cuda | CUDAExecutionProvider | 108.9 |
| cpu | CPUExecutionProvider | 26.9 |

