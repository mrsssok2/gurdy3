# Phase 4 detector evaluation — det_v34_s.onnx on datasets/synth_v33_far/test (389 images)

| class | GT | AP50 | precision@0.35 | recall@0.35 |
|---|---|---|---|---|
| box | 39 | 0.925 | 0.833 | 0.897 |
| barrel | 37 | 0.890 | 0.941 | 0.865 |
| fire_extinguisher | 43 | 0.999 | 1.000 | 0.977 |
| traffic_cone | 43 | 0.928 | 0.929 | 0.907 |
| toolbox | 27 | 0.993 | 0.794 | 1.000 |
| mannequin | 201 | 0.958 | 0.969 | 0.935 |
| chair | 37 | 0.839 | 0.769 | 0.811 |
| small_box | 23 | 0.842 | 0.826 | 0.826 |
| mini_toolbox | 48 | 0.865 | 0.951 | 0.812 |
| can | 18 | 0.833 | 0.882 | 0.833 |
| mini_cone | 400 | 0.974 | 0.987 | 0.955 |
| mini_extinguisher | 33 | 0.939 | 1.000 | 0.848 |
| **mAP50** | | **0.915** | | |

mAP50 over the 7 old classes with GT: 0.933
small-class detections (score >= 0.35) in images without that class: 7 in 389 images

3D centre error (camera frame, 708 true positives): median 0.020 m, mean 0.102 m, p90 0.147 m; median range 2.32 m

| provider | active | FPS (inference only) |
|---|---|---|
| cpu | CPUExecutionProvider | 8.0 |

- cuda: CUDA provider not available (got CPUExecutionProvider), skipped
