| check | target | det_v2_s | det_v32_s | det_v34_s |
|---|---|---|---|---|
| old classes mAP50, synth_v1 test | >= det_v2_s - 0.01 | 0.922 | 0.929 PASS | 0.943 PASS |
| old classes mAP50, synth_v2 test | >= det_v2_s - 0.01 | 0.871 | 0.876 PASS | 0.889 PASS |
| small classes mAP50, synth_v3_wrist test | >= 0.80 | - | 0.988 PASS | 0.989 PASS |
| small classes mAP50, synth_v3_body test | >= 0.70 | - | 0.969 PASS | 0.985 PASS |
| small classes mAP50, synth_v32_wrist test | >= 0.80 | - | 0.987 PASS | 0.985 PASS |
| small classes mAP50, synth_v32_body test | >= 0.70 | - | 0.897 PASS | 0.954 PASS |
| **acceptance (old + v3 sets)** | | | **PASS** | **PASS** |

Per small class, synth_v3_body test (AP50): det_v32_s: small_box 0.937, mini_toolbox 0.985, can 0.963, mini_cone 0.973, mini_extinguisher 0.987; det_v34_s: small_box 0.968, mini_toolbox 0.992, can 0.983, mini_cone 0.991, mini_extinguisher 0.989
Per small class, synth_v3_wrist test (AP50): det_v32_s: small_box 0.978, mini_toolbox 0.990, can 1.000, mini_cone 0.972, mini_extinguisher 1.000; det_v34_s: small_box 0.968, mini_toolbox 0.990, can 1.000, mini_cone 0.986, mini_extinguisher 1.000
