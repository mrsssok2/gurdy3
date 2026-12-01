Recall by distance, small classes, model `models/detector/det_v33_s.onnx`, split test, conf 0.35 (vision/recall_by_distance.py)

**datasets/synth_v3_body (test)**

| distance | instances | labelled | unlabelled, expected tiny | unlabelled, other (occluded / cut) | recall all | recall labelled | recall on tiny unlabelled |
|---|---|---|---|---|---|---|---|
| < 1 m | 256 | 253 | 0 | 3 | 98.4 % | 99.6 % | - |
| 1-2 m | 317 | 292 | 8 | 17 | 91.8 % | 97.6 % | 62.5 % |
| 2-3 m | 90 | 53 | 23 | 14 | 66.7 % | 90.6 % | 43.5 % |
| > 3 m | 188 | 7 | 172 | 9 | 23.9 % | 100.0 % | 20.9 % |
| all | 851 | 605 | 203 | 43 | 76.1 % | 97.9 % | 25.1 % |

**datasets/synth_v32_body (test)**

| distance | instances | labelled | unlabelled, expected tiny | unlabelled, other (occluded / cut) | recall all | recall labelled | recall on tiny unlabelled |
|---|---|---|---|---|---|---|---|
| < 1 m | 256 | 253 | 0 | 3 | 98.4 % | 99.6 % | - |
| 1-2 m | 327 | 305 | 5 | 17 | 91.4 % | 98.0 % | 0.0 % |
| 2-3 m | 94 | 75 | 8 | 11 | 62.8 % | 78.7 % | 0.0 % |
| > 3 m | 194 | 104 | 85 | 5 | 24.7 % | 46.2 % | 0.0 % |
| all | 871 | 737 | 98 | 36 | 75.5 % | 89.3 % | 0.0 % |

**datasets/synth_v32_wrist (test)**

| distance | instances | labelled | unlabelled, expected tiny | unlabelled, other (occluded / cut) | recall all | recall labelled | recall on tiny unlabelled |
|---|---|---|---|---|---|---|---|
| < 1 m | 456 | 454 | 0 | 2 | 98.9 % | 99.3 % | - |
| 1-2 m | 32 | 6 | 4 | 22 | 9.4 % | 50.0 % | 0.0 % |
| 2-3 m | 34 | 1 | 21 | 12 | 2.9 % | 100.0 % | 0.0 % |
| > 3 m | 66 | 1 | 65 | 0 | 1.5 % | 100.0 % | 0.0 % |
| all | 588 | 462 | 90 | 36 | 77.6 % | 98.7 % | 0.0 % |

**datasets/synth_v33_far (test)**

| distance | instances | labelled | unlabelled, expected tiny | unlabelled, other (occluded / cut) | recall all | recall labelled | recall on tiny unlabelled |
|---|---|---|---|---|---|---|---|
| < 1 m | 88 | 88 | 0 | 0 | 98.9 % | 98.9 % | - |
| 1-2 m | 163 | 150 | 0 | 13 | 90.2 % | 98.0 % | - |
| 2-3 m | 187 | 157 | 8 | 22 | 74.3 % | 88.5 % | 0.0 % |
| > 3 m | 193 | 116 | 76 | 1 | 31.1 % | 51.7 % | 0.0 % |
| all | 631 | 511 | 84 | 36 | 68.6 % | 84.7 % | 0.0 % |

