# Phase 4 detector evaluation — det_v34_s.onnx on datasets/synth_v3_body/test (565 images)

| class | GT | AP50 | precision@0.35 | recall@0.35 |
|---|---|---|---|---|
| box | 61 | 0.635 | 0.722 | 0.639 |
| barrel | 36 | 0.969 | 1.000 | 0.917 |
| fire_extinguisher | 53 | 0.962 | 0.962 | 0.962 |
| traffic_cone | 66 | 0.918 | 0.870 | 0.909 |
| toolbox | 63 | 0.964 | 0.938 | 0.952 |
| mannequin | 194 | 0.892 | 0.903 | 0.861 |
| chair | 72 | 0.881 | 0.857 | 0.833 |
| small_box | 78 | 0.968 | 0.768 | 0.974 |
| mini_toolbox | 153 | 0.992 | 0.884 | 0.993 |
| can | 149 | 0.983 | 0.848 | 0.973 |
| mini_cone | 135 | 0.991 | 0.893 | 0.993 |
| mini_extinguisher | 104 | 0.989 | 0.851 | 0.990 |
| **mAP50** | | **0.929** | | |

mAP50 over the 7 old classes with GT: 0.889
small-class detections (score >= 0.35) in images without that class: 85 in 565 images

3D centre error (camera frame, 985 true positives): median 0.017 m, mean 0.092 m, p90 0.136 m; median range 1.62 m

| provider | active | FPS (inference only) |
|---|---|---|
| cpu | CPUExecutionProvider | 8.1 |

- cuda: CUDA provider not available (got CPUExecutionProvider), skipped
