Recall by distance, small classes, model `models/detector/det_v32_s.onnx`, split test, conf 0.35 (vision/recall_by_distance.py)

**datasets/synth_v3_body (test)**

| distance | instances | labelled | unlabelled, expected tiny | unlabelled, other (occluded / cut) | recall all | recall labelled | recall on tiny unlabelled |
|---|---|---|---|---|---|---|---|
| < 1 m | 256 | 253 | 0 | 3 | 98.4 % | 99.6 % | - |
| 1-2 m | 317 | 292 | 8 | 17 | 91.5 % | 97.6 % | 50.0 % |
| 2-3 m | 90 | 53 | 23 | 14 | 64.4 % | 88.7 % | 39.1 % |
| > 3 m | 188 | 7 | 172 | 9 | 21.3 % | 100.0 % | 18.0 % |
| all | 851 | 605 | 203 | 43 | 75.2 % | 97.7 % | 21.7 % |

**datasets/synth_v32_body (test)**

| distance | instances | labelled | unlabelled, expected tiny | unlabelled, other (occluded / cut) | recall all | recall labelled | recall on tiny unlabelled |
|---|---|---|---|---|---|---|---|
| < 1 m | 256 | 253 | 0 | 3 | 98.4 % | 99.6 % | - |
| 1-2 m | 327 | 305 | 5 | 17 | 90.5 % | 97.0 % | 0.0 % |
| 2-3 m | 94 | 75 | 8 | 11 | 60.6 % | 76.0 % | 0.0 % |
| > 3 m | 194 | 104 | 85 | 5 | 21.1 % | 39.4 % | 0.0 % |
| all | 871 | 737 | 98 | 36 | 74.2 % | 87.7 % | 0.0 % |

**datasets/synth_v32_wrist (test)**

| distance | instances | labelled | unlabelled, expected tiny | unlabelled, other (occluded / cut) | recall all | recall labelled | recall on tiny unlabelled |
|---|---|---|---|---|---|---|---|
| < 1 m | 456 | 454 | 0 | 2 | 98.9 % | 99.3 % | - |
| 1-2 m | 32 | 6 | 4 | 22 | 12.5 % | 66.7 % | 0.0 % |
| 2-3 m | 34 | 1 | 21 | 12 | 2.9 % | 100.0 % | 0.0 % |
| > 3 m | 66 | 1 | 65 | 0 | 1.5 % | 100.0 % | 0.0 % |
| all | 588 | 462 | 90 | 36 | 77.7 % | 98.9 % | 0.0 % |

**datasets/synth_v33_far (test)**

| distance | instances | labelled | unlabelled, expected tiny | unlabelled, other (occluded / cut) | recall all | recall labelled | recall on tiny unlabelled |
|---|---|---|---|---|---|---|---|
| < 1 m | 88 | 88 | 0 | 0 | 97.7 % | 97.7 % | - |
| 1-2 m | 163 | 150 | 0 | 13 | 89.6 % | 97.3 % | - |
| 2-3 m | 187 | 157 | 8 | 22 | 71.7 % | 85.4 % | 0.0 % |
| > 3 m | 193 | 116 | 76 | 1 | 28.5 % | 47.4 % | 0.0 % |
| all | 631 | 511 | 84 | 36 | 66.7 % | 82.4 % | 0.0 % |

