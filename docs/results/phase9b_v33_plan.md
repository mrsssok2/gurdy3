# Phase 9b v3.3: retrain for mini cones seen from far (PLAN; RUN 2026-12-01)

**Result: det_v33_s NOT adopted, det_v32_s stays** (far recall +0.017, needed +0.10): `phase9b_v33_result.md`.

Prepared 2026-12-01 on the CPU (no render, no training). Planned to run overnight on 2026-12-02 on this laptop, under the GPU lock.

## Why

Mini cones are found close up but missed at search range:

* det_v32_s small-class recall on the synth_v32_body test set by distance (`phase9b_recall_by_distance_det_v32_s.md`):

  | distance | recall |
  |---|---|
  | < 1 m | 98.4 % |
  | 1-2 m | 90.5 % |
  | 2-3 m | 60.6 % |
  | > 3 m | 21.1 % |

* In Gazebo, mini_cone_3 was seen as an orange cone only 6x in a 468 s search, and was never confirmed (overnight_1129).
* Mini cones are 2 of the 5 full-fetch failures in overnight_1128 (cone 1/3).

Cause in the data: the `v3-body` scene sampler put the body camera only **0.3-2.0 m** from a small object
(`vision/scene_small.py sample_views_v3`). The detector has seldom seen a small object beyond 2 m, which is where a fetch search sees it.

The colour label (brown vs orange) is a separate rule (`gurdy_core/vision/color_match.py`, fixed 2026-11-29). This retrain does not
change it.

## What

**1. New profile `v3-body-far`** (`vision/scene_small.py`).
* Body camera, at least 2 mini cones per scene in the catalogue's coloured variants.
* Of the small-object views, 80 % aim at a mini cone, and 70 % of them are 1.5-3.5 m away.
* Mini-cone sightings per 40 scenes:

  | profile | < 1 m | 1-2 m | 2-3 m | > 3 m |
  |---|---|---|---|---|
  | v3-body | 42 | 71 | 18 | 35 |
  | v3-body-far | 88 | 138 | 170 | 146 |

* The `v3-body` / `v3-wrist` sampling is byte-identical to before. A test pins the hash of 20 scenes each.

**2. New set `datasets/synth_v33_far`.**
* 240 scenes x 12 views, seed 33, v3.1 label rule.
* Split by scene 14/3/3, as for every set.

**3. Training.**
* Fine-tune det_v32_s (`vision/runs/det_v32_s/weights/best.pt`) for a FIXED 40 epochs, with 2 workers (INC-20261129-01).
* Training mix `datasets/synth_v12323.yaml`: v1 + v2 + v32_body + v32_wrist + v33_far.
* Resumable after a power cut.

**4. Evaluation.**
* det_v33_s on v1, v2, v3_body, v3_wrist, v32_body, v32_wrist and v33_far.
* det_v32_s on v33_far, for comparison.
* Recall by distance for both models, and mini-cone recall JSONs on the far set and on the coloured (v32) sets.

**5. Decision** (`scripts/p9b_v33_decide.py`, set before any result). Switch to det_v33_s ONLY if all of these hold:
* (a) The agreed acceptance passes (`p9b_report.py`): old classes drop <= 0.01 mAP50 vs det_v2_s; small classes >= 0.80 wrist /
  >= 0.70 body.
* (b) Mini-cone recall on the synth_v33_far test split is >= det_v32_s's **+ 0.10** (absolute).
* (c) Coloured mini-cone recall on the synth_v32 test sets is >= det_v32_s's **- 0.02** (absolute).

Missing data never switches. Otherwise det_v32_s stays. Without `APPLY=1` the result is a decision only. Rollback:
`detector_model:=det_v32_s.onnx`.

## UPDATE 2026-12-01: training moves to Vast (CLAUDE.md hard rule 10)

The local run rendered synth_v33_far (240/240 scenes). The laptop then shut down at epoch 7/40 of the training
(`laptop_shutdown_1201.md`, INC-20261201-10). The training is NOT resumed locally; the rendered set is reused. Flow
(`scripts/p9b_v33_vast.sh`):
1. laptop `pack`: datasets + det_v32_s weights + code at HEAD, with a sha256 manifest.
2. upload.
3. box: `box /workspace`. Preflight, then a 1-epoch speed probe, then a STOP (y/N) showing the projected cost from PRICE_PER_H. Then
   40 epochs, ONNX export, the same eval as below, and the results tar.
4. laptop `unpack RESULTS.tar SHA`: verify, then `p9b_v33_night.sh report` + `decide` on the CPU.

Upload via Google Drive (user's upload ~10 MB/min, so no upload on a billed box): `TRAIN_ONLY=1 scripts/p9b_v33_vast.sh pack` makes
ONE file `~/vast_upload/p9b_v33/p9b_v33_upload.tar` (+ `.sha256`) with the train + val splits of the 5 training sets only, the det_v32_s
weights and the code at HEAD. The box downloads it from the Drive share (gdown), skips the eval (no test splits there) and returns only the
training outputs; `unpack` then runs `p9b_v33_night.sh eval` on the laptop (ONNX inference, under the lock + quiet gate; rule 10 bans
training, not inference), then report + decide.

Trained on Vast 2026-12-01 (RTX 4090, torch 2.5.1+cu124 installed by hand, 40 epochs ~25 min; environment vs the laptop image:
`data/p9b_v33/box_env.md`). Results tar sha256 8e8868c2dc837c41dc88ed09d476a66293aaaa9b9473e1a1e37f4c184e39291b; eval + decision on the
laptop via `scripts/queue_p9b_v33_unpack.sh` (decision only, APPLY never set).

The decision rule and the acceptance are unchanged. The laptop's partial epochs are not used (`data/p9b_v33/det_v33_s_results_cut_at_epoch7.csv`
is kept for the record). The section below is the original local plan, superseded for training.

## The command (overnight 2026-12-02, SUPERSEDED: no YOLO training on the laptop)

```bash
nohup scripts/p9b_v33_night.sh all > /tmp/p9b_v33.out 2>&1 &
```

* It waits until the GPU lock is free AND load1 < 8 for 5 min, then holds the lock for the whole run.
* It refuses to start when `docker ps` is not empty.
* Stages: `plan|render|train|eval|report|decide`. Each stage is resumable, so after a power cut run the same command again.
* The runtime detector is NOT switched unless you add `APPLY=1` (or run `APPLY=1 scripts/p9b_v33_night.sh decide` after reviewing).

Estimated time, from rates measured on 2026-11-27/28 (`p9b_v32_night.sh` header). These are estimates, not measurements:

| stage | estimate |
|---|---|
| render | 240 scenes x 11.7 s = ~47 min |
| train | 49.5 s / epoch on ~8.0k images. The mix grows to ~10k (+~2.0k far images), so ~62 s / epoch x 40 = ~41 min |
| eval | ~15 min |
| **total** | **~1 h 45 min** + the 5 min quiet gate |

Disk: ~0.5 GB for the new set (synth_v32_body is 572 MB for 350 scenes).

## After the run

1. Read `docs/results/phase9b_v32_vs_v33.md`, `docs/results/data/p9b_v33/decision.json` and the far recall by distance.
2. Regenerate RESULTS.md if a result file was committed.
3. If it switches: Gazebo fetch retest of the mini cones, then a 1-placement run per small class as a regression check. The synthetic
   test sets cannot show Gazebo behaviour.

## Tests (host, CPU)

* `vision/tests/test_small_objects.py`: the far profile is deterministic and labelled, has at least 2 cones and at least 3 colours, and
  far sightings outnumber near ones; the old v3 profiles are pinned by hash.
* `brain/tests/test_p9b_v33.py`: the decision rule (each condition; missing data never switches), `--apply` edits only on a switch, and
  the night script's syntax, lock, quiet gate and main().
