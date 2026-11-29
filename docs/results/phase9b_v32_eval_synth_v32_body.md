# Phase 4 detector evaluation — det_v32_s.onnx on datasets/synth_v32_body/test (576 images)

| class | GT | AP50 | precision@0.35 | recall@0.35 |
|---|---|---|---|---|
| box | 61 | 0.629 | 0.780 | 0.525 |
| barrel | 36 | 0.971 | 1.000 | 0.944 |
| fire_extinguisher | 53 | 0.979 | 0.962 | 0.962 |
| traffic_cone | 66 | 0.920 | 0.952 | 0.909 |
| toolbox | 63 | 0.948 | 0.935 | 0.921 |
| mannequin | 194 | 0.897 | 0.908 | 0.866 |
| chair | 72 | 0.897 | 0.873 | 0.861 |
| small_box | 117 | 0.818 | 0.978 | 0.778 |
| mini_toolbox | 180 | 0.910 | 0.988 | 0.878 |
| can | 183 | 0.901 | 0.988 | 0.863 |
| mini_cone | 152 | 0.934 | 0.986 | 0.914 |
| mini_extinguisher | 123 | 0.924 | 0.982 | 0.894 |
| **mAP50** | | **0.894** | | |

mAP50 over the 7 old classes with GT: 0.892
small-class detections (score >= 0.35) in images without that class: 6 in 576 images

3D centre error (camera frame, 938 true positives): median 0.017 m, mean 0.091 m, p90 0.149 m; median range 1.54 m

| provider | active | FPS (inference only) |
|---|---|---|
| cuda | CUDAExecutionProvider | 175.8 |
| cpu | CPUExecutionProvider | 39.1 |

