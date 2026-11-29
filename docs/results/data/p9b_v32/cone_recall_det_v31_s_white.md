Recall by distance, mini_cone, model `models/detector/det_v31_s.onnx`, split test, conf 0.35 (vision/recall_by_distance.py)

**datasets/synth_v31_body (test)**

| distance | instances | labelled | unlabelled, expected tiny | unlabelled, other (occluded / cut) | recall all | recall labelled | recall on tiny unlabelled |
|---|---|---|---|---|---|---|---|
| < 1 m | 55 | 55 | 0 | 0 | 100.0 % | 100.0 % | - |
| 1-2 m | 58 | 57 | 0 | 1 | 98.3 % | 100.0 % | - |
| 2-3 m | 23 | 20 | 0 | 3 | 78.3 % | 90.0 % | - |
| > 3 m | 28 | 17 | 11 | 0 | 39.3 % | 64.7 % | 0.0 % |
| all | 164 | 149 | 11 | 4 | 86.0 % | 94.6 % | 0.0 % |

**datasets/synth_v31_wrist (test)**

| distance | instances | labelled | unlabelled, expected tiny | unlabelled, other (occluded / cut) | recall all | recall labelled | recall on tiny unlabelled |
|---|---|---|---|---|---|---|---|
| < 1 m | 72 | 72 | 0 | 0 | 98.6 % | 98.6 % | - |
| 1-2 m | 7 | 1 | 0 | 6 | 0.0 % | 0.0 % | - |
| 2-3 m | 9 | 0 | 4 | 5 | 0.0 % | - | 0.0 % |
| > 3 m | 8 | 0 | 8 | 0 | 0.0 % | - | 0.0 % |
| all | 96 | 73 | 12 | 11 | 74.0 % | 97.3 % | 0.0 % |

