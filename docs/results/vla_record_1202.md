# VLA demo recording, night 2026-12-02 -> 03 (plan: `vla_plan.md`; scripts `vla_record_night.sh`, `queue_vla_after_blind_1202.sh`)

## Smoke tests (pass criteria fixed before the run: `gurdy_core.demo_recorder.SMOKE_*`)

| smoke | recorder | episodes | GT successes | worst frame fill | verdict |
|---|---|---|---|---|---|
| 1 (seed 9000, 16:53 UTC) | rows on a WALL-clock timer | 10 | 10 | 0.486 | FAIL (frame fill) |
| 2 (seed 9001, 18:50 UTC) | rows on SIM time (fix INC-20261202-06, user-approved re-smoke) | 10 | 10 | 1.0 | PASS |

Before these two, a run at 16:29 UTC recorded 0 tries: a deadline argument with a space was split by grasp_test.sh
(INC-20261202-04). Smoke 1's episodes are not used: their rows are not at 10 Hz sim, so `vla_export` rejects them.

## Recording (`data/vla_record_1202/chunks.txt`)

- **Chunks:** 8 of 50 tries each (seeds 1-8), 19:09-00:57 UTC, 38-40 min per chunk.
- **Tries:** 398 recorded, 398 successes by sim ground truth.
- **Missing:** 2 tries left no episode (chunks 1 and 5: 49 each). Recording starts only at the aligned pose, so a try that ends
  earlier leaves no episode; not investigated.
- **Placements:** random offsets within +-5 cm, random object yaw for cube / toolbox, all lab4_fetch instances. Seeds are < 10000,
  and the 3 fixed grasp_test offsets are excluded.
- **Caution:** 100 % success here means the scripted pipeline succeeded on these placements. It says nothing about a VLA.

## Pack (`scripts/vla_vast.sh pack`, `data/vla_record_1202/vla_v1_selection.json`)

- **Episodes:** 408 selected (398 + 10 from smoke 2), 0 rejected. Per class: small_box 82, mini_toolbox 82, can 82, mini_cone 82,
  mini_extinguisher 80.
- **Split:** train 366, val 42 (deterministic by name).
- **Size:** 215,024 JPEG frames (wrist + body), upload tar 1.2 GB.
- **sha256:** `084dc2775e79940dc261116321322788d5ef339793c0725b064124b95af47e31` (`~/vast_upload/vla_v1/vla_v1_upload.tar`).
- **Plan target met:** the plan asked for 300 successful train + 50 val (60 per class). Train is 366 (>= 300), and each class has
  >= 72 train episodes. Val is 42 (< 50).
- **Untested on the box:** the LeRobot conversion and training path has never run; there is no lerobot on the laptop. The box's
  2-episode conversion smoke and the probe are its first runs, before the y/N.
