Recall by distance, small classes, model `models/detector/det_v34_s.onnx`, split test, conf 0.35 (vision/recall_by_distance.py)

**datasets/synth_v3_body (test)**

| distance | instances | labelled | unlabelled, expected tiny | unlabelled, other (occluded / cut) | recall all | recall labelled | recall on tiny unlabelled |
|---|---|---|---|---|---|---|---|
| < 1 m | 256 | 253 | 0 | 3 | 98.4 % | 99.6 % | - |
| 1-2 m | 317 | 292 | 8 | 17 | 93.1 % | 99.0 % | 62.5 % |
| 2-3 m | 90 | 53 | 23 | 14 | 74.4 % | 96.2 % | 52.2 % |
| > 3 m | 188 | 7 | 172 | 9 | 40.4 % | 100.0 % | 37.8 % |
| all | 851 | 605 | 203 | 43 | 81.1 % | 99.0 % | 40.4 % |

**datasets/synth_v32_body (test)**

| distance | instances | labelled | unlabelled, expected tiny | unlabelled, other (occluded / cut) | recall all | recall labelled | recall on tiny unlabelled |
|---|---|---|---|---|---|---|---|
| < 1 m | 256 | 253 | 0 | 3 | 98.4 % | 99.6 % | - |
| 1-2 m | 327 | 305 | 5 | 17 | 92.4 % | 99.0 % | 0.0 % |
| 2-3 m | 94 | 75 | 8 | 11 | 71.3 % | 89.3 % | 0.0 % |
| > 3 m | 194 | 104 | 85 | 5 | 41.8 % | 77.9 % | 0.0 % |
| all | 871 | 737 | 98 | 36 | 80.6 % | 95.3 % | 0.0 % |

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
| 1-2 m | 163 | 150 | 0 | 13 | 90.8 % | 98.7 % | - |
| 2-3 m | 187 | 157 | 8 | 22 | 81.3 % | 96.8 % | 0.0 % |
| > 3 m | 193 | 116 | 76 | 1 | 49.2 % | 81.0 % | 1.3 % |
| all | 631 | 511 | 84 | 36 | 76.2 % | 93.9 % | 1.2 % |

