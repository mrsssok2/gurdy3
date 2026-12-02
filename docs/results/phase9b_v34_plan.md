# Phase 9b v3.4: far mini cones with a 2x input. PLAN and pre-registered rule (written 2026-12-02, before any run)

This follows `phase9b_v33_result.md`. det_v33_s was not adopted: far mini-cone recall went 0.744 -> 0.761, and the rule needed
+0.10. More far scenes at the same 256x320 input helped only a little (beyond 3 m: +4.5 points). At that distance a cone is only a
few pixels.

## Change

The only intended difference from v3.3 is the input resolution.

- **Input:** the 320x240 camera frame is upscaled 2x. Training uses `imgsz 640`, and the ONNX takes 512x640.
- **Runtime:** `OnnxDetector` reads the input size from the ONNX, so the runtime code needs no change.
- **Data:** the same as v3.3, with no new render (rule 10, and no lock needed): v1 + v2 + v32_body + v32_wrist + v33_far.
  synth_v33_far is listed twice in the training list, so it is oversampled 2x. Test splits are unchanged.
- **Start weights:** fine-tune from det_v33_s, a FIXED 40 epochs, on Vast (`scripts/p9b_v34_vast.sh`).
- **Comparison:** against det_v32_s, the runtime detector.

## Pre-registered decision (`scripts/p9b_v34_decide.py`; constants pinned by `brain/tests/test_p9b_v34.py`)

Switch to det_v34_s ONLY if ALL of these hold:

- **(a)** The agreed acceptance passes (`p9b_report.py`): old classes drop at most 0.01 mAP50 vs det_v2_s; small classes reach
  at least 0.80 on wrist and 0.70 on body.
- **(b)** Mini-cone recall on the synth_v33_far TEST split is at least det_v32_s **+ 0.10** (absolute, all instances, the same
  measure as v3.3). Note: 42 of the 465 cones are unlabelled-too-small and count as misses, so the best possible is ~0.91.
- **(c)** Coloured mini-cone recall on the synth_v32 test sets is at least det_v32_s **- 0.02**.
- **(d) NEW:** runtime cost on the LAPTOP RTX 4050, measured with the CUDA provider through the runtime path
  (`vision/bench_onnx.py`, 300 real test frames after 30 warm-up, under the GPU lock):
  - median at most **25 ms** and p95 at most **40 ms** per frame;
  - a silent CPU fallback counts as a fail.

  Today's det_v32_s at 256x320 is measured in the same run, for the record.

Missing data never switches. Without `APPLY=1` it is a decision only. Rollback: `detector_model:=det_v32_s.onnx`. A pass is a
synthetic-test claim. A Gazebo fetch check would come after a switch, and only if the user decides so.

## Cost (estimate; the box's 1-epoch probe prints the projection before y/N)

- v3.3 took 40 epochs in 24 min at 320 on a Vast RTX 4090 ($0.361/h).
- At 640 the pixels are 4x, and the far set appears twice. Estimate: training **~1.3-2 h**, plus eval at 512x640 and setup
  ~0.4 h, so **~1.7-2.4 h ≈ $0.6-0.9** at $0.361/h.
- The upload is ~2 GB (the same datasets as the v3.3 pack).

## Steps

1. Laptop: `scripts/p9b_v34_vast.sh pack`.
2. Box: the command block that pack prints (preflight: manifest, nvidia-smi, driver >= 550, torch.cuda; probe; STOP y/N).
3. Laptop: `unpack RESULTS.tar SHA`.
4. Laptop: `bench`, under the lock (~5 min).
5. Laptop: `decide`.
