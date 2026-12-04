# Faster gait v1 (speed_v1): result 2026-12-03, NOT ADOPTED

Pre-registered adoption rule: `docs/results/speed_gait_v1_plan.md` (on branch `speed-gait-v1`), fixed before training.
Training: `speed_v1` = terrain_dr2 15M widened with 2 load inputs, `rl/configs/speed_v1.yaml`, 40M steps on a Vast CPU box (5.25 h).
Evaluation (laptop, rl image, one GPU lock, `scripts/queue_gait_eval.sh` on `speed-gait-v1`): rule 1 = every 5M checkpoint on
validation seeds 0-99, each must have 0 failed starts in the 144-start gate at the new command limits.

| checkpoint | failed starts (of 144) |
|---|---|
| 5M | 32 |
| 10M | 64 |
| 15M | 56 |
| 20M | 80 |
| 25M | 48 |
| 30M | 56 |
| 35M | 48 |
| 40M | 56 |

**Rule 1 FAILED: no checkpoint passed the start gate, so none was selected.** The held-out suite `rl/heldout/speed_v1.yaml` was
NOT run (it stays unspent) and C10 (Gazebo) was not built. The walking policy stays **terrain_dr2 15M**. Data:
`docs/results/data/gait_v1_eval/` (select.txt, run.log, brief.txt; the per-checkpoint validation JSONs stay in the gait worktree).
