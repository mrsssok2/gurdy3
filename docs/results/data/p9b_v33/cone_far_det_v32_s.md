Recall by distance, mini_cone, model `models/detector/det_v32_s.onnx`, split test, conf 0.35 (vision/recall_by_distance.py)

**datasets/synth_v33_far (test)**

| distance | instances | labelled | unlabelled, expected tiny | unlabelled, other (occluded / cut) | recall all | recall labelled | recall on tiny unlabelled |
|---|---|---|---|---|---|---|---|
| < 1 m | 77 | 77 | 0 | 0 | 97.4 % | 97.4 % | - |
| 1-2 m | 139 | 127 | 0 | 12 | 89.9 % | 98.4 % | - |
| 2-3 m | 139 | 120 | 3 | 16 | 76.3 % | 88.3 % | 0.0 % |
| > 3 m | 110 | 70 | 39 | 1 | 36.4 % | 57.1 % | 0.0 % |
| all | 465 | 394 | 42 | 29 | 74.4 % | 87.8 % | 0.0 % |

