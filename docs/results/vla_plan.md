# VLA for the arm fetch: PLAN only (no data, no pack, nothing trained)

Written 2026-12-02. This is the ROADMAP item "Upgrades after core 1". **The core comes first**: the fetch blind suite and the final
combined test. Nothing below starts before the user says so. Numbers marked *estimate* are not measured.

## What the VLA would do (scope)

The VLA replaces **only the grasp segment** of the fetch. Today that segment is: wrist servo, then wrist yaw, then MoveIt
pre-grasp, then descend and squeeze, then lift. In the VLA version it is: instruction + wrist RGB + body RGB + arm joint state in,
arm + gripper joint targets out.

The segment starts when the arm is at `servo_view` and the object is in the zone behind the robot, after the approach has finished.
It ends when the object is lifted and held. Everything else stays the same: search, Nav2, approach, carry, place and hand-over.

The success claim still comes **only** from the existing checks: finger width plus the payload hold check
(`gurdy_core/hold_check.py`) plus ground truth in the sim. It never comes from the VLA.

## Model

**SmolVLA** (LeRobot, ~450 M parameters, flow-matching action chunks). The base checkpoint `lerobot/smolvla_base` was pretrained
on community SO-100 arm data. Our arm has 5 DOF + a gripper, so 6 action dims, the same size as the SO-100. The camera layout and
the embodiment still differ, so it is a fine-tune, not zero-shot.

Inference has to fit next to the runtime set (Gazebo + detector + LLM = 3.4 GiB VRAM) on the laptop's 6 GB RTX 4050 at **10 Hz
or faster** (`arm.yaml` `rate_hz: 10`). *Estimate*: ~1 GB at fp16. This is the first thing to measure.

Fallback if SmolVLA doesn't fit or is too slow: ACT (LeRobot, ~80 M parameters, no language). Language is not needed for one
object per episode, because the fetch already chooses the object.

## Data

- **Source:** scripted demos in Gazebo from the working pipeline (`scripts/grasp_test.py` placement + the grasp_test pipeline, world
  `lab4_fetch`, the 5 small classes, coupled fingers). **Only episodes that succeed by ground truth are kept** as demos. Failures
  are logged and counted, but not used.
- **Recorded per step (10 Hz):** wrist RGB 320x240, body RGB 320x240, 6 joint positions (5 arm + gripper), the commanded targets
  (= actions), the instruction ("pick up the red cube"), and the GT object pose (eval only, never an input).
- **Format:** LeRobot dataset (parquet + mp4).
- **Variety:** random placements inside the reach zone with offsets ±5 cm and random yaw, all colour variants, and lighting
  randomised if the world supports it. Plus **perturbed starts**: the arm starts 1-3 cm / 5-10° off the servo pose, so the VLA
  learns to correct, not only to replay.
- **How much:** 300 successful train episodes (60 per class) + 50 val. LeRobot's guidance is about 50 episodes per task; 60 per
  class is above that. At ~15-25 s per episode, that is ~60 k frames per camera; *estimate* ~1-2 GB as mp4.
- **Collection time** (measured per try in `data/grasp_test/coupled_1128/tries.jsonl`): 41-60 s wall per try at RTF 0.85, plus
  stack restarts. Today's pipeline succeeds by ground truth on about 80-100 % of grasp-only tries (coupled_1128: 9/9; all5x3:
  13/15), so ~400 tries are needed. That is **~6-7 h of Gazebo under the GPU lock, about one night** (*estimate*). Rule 10 doesn't
  apply: this is recording, not YOLO training.

## Held-out grasp suite: written FIRST

The user, or an independent author, writes the held-out suite **before any data collection**. It is about 30 placements: 5 classes
× 6, with offsets, yaws and colour variants. Its seeds are never used for training data. The suite is committed alone, with its
sha256 recorded. I don't open it after that, as with the blind VLN suites.

Both the VLA and today's pipeline run on the same suite and the same code commit, twice each (2 × 30 tries per controller,
~1.5 h under the lock).

## Compute and cost

| item | box | estimate |
|---|---|---|
| fine-tune smolvla_base, ~20 k steps (LeRobot default), batch 32-64 | Vast RTX 4090 24 GB ($0.361/h measured for VLN v1/v2) | 3-6 h of training + ~0.5 h setup / upload / download = **~$1.3-2.4** |
| fallback if the 4090 runs out of memory or is too slow | Vast A100 40/80 GB (~$0.7-1.2/h, Vast prices move) | 2-4 h, **~$2-5** |
| ACT fallback | 4090 | ~1-2 h, **<$1** |

The ROADMAP cap is ₹1000 shared, about $11, so every option fits. The box's own probe measures throughput before a y/N prompt, as
in `vln_sft_vast.sh`. A pack script in that pattern comes later, not now. Results come back through Drive (rclone) or a browser
download.

## Pre-registered decision rule (fixed now, before any data)

On the held-out suite, sim ground truth, 2 runs × 30 tries per controller, same commit. **All** of these must hold for the VLA to
replace today's grasp pipeline:

1. **Success:** VLA ≥ pipeline + 6 of 60 tries (+10 pts). Success = lifted ≥ 3 cm and held 5 s by ground truth.
2. **No new damage:** knocked-over or dropped objects ≤ the pipeline's count. 0 contacts with the robot's own legs. 0 arm-vs-floor
   collisions above the force threshold of the grasp_test scorer.
3. **Honesty unchanged:** 0 false "I'm holding it" claims. The claim still comes from the hold check, so a non-zero count means a
   bug.
4. **Runtime:** ≥ 10 Hz control on the laptop GPU with the runtime set loaded, and peak VRAM ≤ 5 GB together (the Phase 5
   budget rule).
5. **End to end:** a full fetch with the VLA, run on the 5 classes once each, does not do worse than the pipeline's latest run of
   the same placements.

If any one fails, the pipeline stays. The VLA may at most be kept as an option behind a flag that is off by default, if the user
decides so. A pass is a **sim-only** claim.

## Honest expectations and risks

- **Imitation of a scripted expert:** the VLA learns from the pipeline's own successes. It can only beat the pipeline by
  generalising from the perturbed starts, for example on off-axis objects (2/13 servo misses, overnight_1127) or slips. Matching
  the pipeline is the likelier outcome. That still fails rule 1.
- **Sim-to-real:** the cameras render clean images with no noise, so a sim VLA says little about real hardware.
- **GPU budget on the laptop:** if rule 4 fails, the rest doesn't matter. Measure it first: a ~10-minute check with the base
  checkpoint and random inputs, before any data is recorded.

## Order (after the core, when the user says go)

1. Inference check on the laptop (rule 4 with the base checkpoint).
2. The held-out suite is written and committed (user or independent author).
3. Recording script + LeRobot export, with tests.
4. One night of recording under the lock.
5. Pack, then Vast fine-tune.
6. Held-out eval of both controllers, then the decision by the rule above.


## Camera mapping (2026-12-03, INC-20261203-05)
The vla_v1 dataset names its cameras `observation.images.body` / `observation.images.wrist`; `lerobot/smolvla_base` expects
`observation.images.camera1/2/3`. The first box probe failed on the names; the box run (training started 05:31 UTC, probe 5.2 h /
$1.96 projected) uses `--rename_map '{"observation.images.body": "observation.images.camera1", "observation.images.wrist":
"observation.images.camera2"}'`. The ONE source of this map is `gurdy_core.vla_export.CAMERA_MAP` (+ `to_policy_keys()`):
`scripts/vla_vast.sh` defaults RENAME_MAP to it and returns `rename_map.json`, the laptop inference check feeds its 2 random
images as body -> camera1, wrist -> camera2 (pass rule unchanged), and the VLA eval / ROS runtime (not written yet) must use
`to_policy_keys()` too (refuses a camera that is not a policy input). camera3 stays unused.
