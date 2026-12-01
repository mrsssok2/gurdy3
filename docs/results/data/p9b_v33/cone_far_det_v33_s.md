Recall by distance, mini_cone, model `models/detector/det_v33_s.onnx`, split test, conf 0.35 (vision/recall_by_distance.py)

**datasets/synth_v33_far (test)**

| distance | instances | labelled | unlabelled, expected tiny | unlabelled, other (occluded / cut) | recall all | recall labelled | recall on tiny unlabelled |
|---|---|---|---|---|---|---|---|
| < 1 m | 77 | 77 | 0 | 0 | 98.7 % | 98.7 % | - |
| 1-2 m | 139 | 127 | 0 | 12 | 89.9 % | 98.4 % | - |
| 2-3 m | 139 | 120 | 3 | 16 | 77.7 % | 90.0 % | 0.0 % |
| > 3 m | 110 | 70 | 39 | 1 | 40.9 % | 64.3 % | 0.0 % |
| all | 465 | 394 | 42 | 29 | 76.1 % | 89.8 % | 0.0 % |

