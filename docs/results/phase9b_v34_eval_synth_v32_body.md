# Phase 4 detector evaluation — det_v34_s.onnx on datasets/synth_v32_body/test (576 images)

| class | GT | AP50 | precision@0.35 | recall@0.35 |
|---|---|---|---|---|
| box | 61 | 0.636 | 0.741 | 0.656 |
| barrel | 36 | 0.969 | 1.000 | 0.917 |
| fire_extinguisher | 53 | 0.962 | 0.962 | 0.962 |
| traffic_cone | 66 | 0.920 | 0.896 | 0.909 |
| toolbox | 63 | 0.964 | 0.938 | 0.952 |
| mannequin | 194 | 0.893 | 0.908 | 0.861 |
| chair | 72 | 0.881 | 0.857 | 0.833 |
| small_box | 117 | 0.920 | 0.963 | 0.889 |
| mini_toolbox | 180 | 0.956 | 0.994 | 0.956 |
| can | 183 | 0.955 | 0.988 | 0.934 |
| mini_cone | 152 | 0.973 | 0.986 | 0.961 |
| mini_extinguisher | 123 | 0.965 | 0.967 | 0.959 |
| **mAP50** | | **0.916** | | |

mAP50 over the 7 old classes with GT: 0.889
small-class detections (score >= 0.35) in images without that class: 6 in 576 images

3D centre error (camera frame, 998 true positives): median 0.017 m, mean 0.091 m, p90 0.132 m; median range 1.63 m

| provider | active | FPS (inference only) |
|---|---|---|
| cpu | CPUExecutionProvider | 8.2 |

- cuda: CUDA provider not available (got CPUExecutionProvider), skipped
