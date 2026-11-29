# Phase 4 detector evaluation — det_v31_s.onnx on datasets/synth_v32_body/test (576 images)

| class | GT | AP50 | precision@0.35 | recall@0.35 |
|---|---|---|---|---|
| box | 61 | 0.625 | 0.778 | 0.574 |
| barrel | 36 | 0.972 | 1.000 | 0.917 |
| fire_extinguisher | 53 | 0.978 | 0.944 | 0.962 |
| traffic_cone | 66 | 0.930 | 0.968 | 0.924 |
| toolbox | 63 | 0.961 | 0.935 | 0.921 |
| mannequin | 194 | 0.901 | 0.898 | 0.866 |
| chair | 72 | 0.868 | 0.899 | 0.861 |
| small_box | 117 | 0.834 | 0.979 | 0.786 |
| mini_toolbox | 180 | 0.905 | 0.810 | 0.900 |
| can | 183 | 0.906 | 0.994 | 0.863 |
| mini_cone | 152 | 0.191 | 1.000 | 0.112 |
| mini_extinguisher | 123 | 0.787 | 0.776 | 0.902 |
| **mAP50** | | **0.821** | | |

mAP50 over the 7 old classes with GT: 0.891
small-class detections (score >= 0.35) in images without that class: 55 in 576 images

3D centre error (camera frame, 826 true positives): median 0.013 m, mean 0.098 m, p90 0.163 m; median range 1.57 m

| provider | active | FPS (inference only) |
|---|---|---|
| cuda | CUDAExecutionProvider | 172.1 |
| cpu | CPUExecutionProvider | 40.3 |

