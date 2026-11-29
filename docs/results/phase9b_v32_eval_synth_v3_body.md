# Phase 4 detector evaluation — det_v32_s.onnx on datasets/synth_v3_body/test (565 images)

| class | GT | AP50 | precision@0.35 | recall@0.35 |
|---|---|---|---|---|
| box | 61 | 0.634 | 0.821 | 0.525 |
| barrel | 36 | 0.971 | 1.000 | 0.944 |
| fire_extinguisher | 53 | 0.979 | 0.962 | 0.962 |
| traffic_cone | 66 | 0.919 | 0.923 | 0.909 |
| toolbox | 63 | 0.948 | 0.935 | 0.921 |
| mannequin | 194 | 0.896 | 0.908 | 0.866 |
| chair | 72 | 0.898 | 0.873 | 0.861 |
| small_box | 78 | 0.937 | 0.851 | 0.949 |
| mini_toolbox | 153 | 0.985 | 0.944 | 0.987 |
| can | 149 | 0.963 | 0.899 | 0.960 |
| mini_cone | 135 | 0.973 | 0.936 | 0.970 |
| mini_extinguisher | 104 | 0.987 | 0.902 | 0.971 |
| **mAP50** | | **0.924** | | |

mAP50 over the 7 old classes with GT: 0.892
small-class detections (score >= 0.35) in images without that class: 46 in 565 images

3D centre error (camera frame, 933 true positives): median 0.017 m, mean 0.092 m, p90 0.149 m; median range 1.53 m

| provider | active | FPS (inference only) |
|---|---|---|
| cuda | CUDAExecutionProvider | 166.6 |
| cpu | CPUExecutionProvider | 38.4 |

