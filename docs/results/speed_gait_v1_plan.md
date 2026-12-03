# Faster gait v1: plan and PRE-REGISTERED adoption rule (written 2026-12-02, before any training or MJX run)

Sources:
- `speed_study_1130.md` section 3: what to train.
- `rl/heldout/speed_v1.yaml`: held-out suite, criteria C1-C10, committed 2026-11-30.
- `mjx_throughput_plan.md`: whether a GPU pays off.

## Adoption rule (fixed now; nothing in it may change after the first training step)

1. **Checkpoint selection, before any held-out number is seen:**
   - Candidates are the checkpoints every 5M steps.
   - A candidate must pass the 144-start gate (rl/eval.py, at the NEW command limits) with 0 failures.
   - Among those, pick the lowest mean |ratio - 1| at (0.22, 0, 0), (0, 0.13, 0) and (0, 0, 0.8), loads none / arm_folded /
     arm_80g, on **validation seeds 0-99** (never seeds >= 10000).
   - Ties go to the earlier checkpoint.
   - **Exactly one** checkpoint goes to the held-out suite.
2. **Held-out:** speed_v1 C1-C9 in MuJoCo, on that one checkpoint and the baseline terrain_dr2 15M, scored by the same runner on
   the same seeds 10000-10019. **All of C1-C9 must pass.** The suite is then spent and becomes a regression set. If a later
   policy claims a pass, it needs a new held-out suite.
3. **C10 in Gazebo** (lab4 flat, arm folded, 3 × 30 s at vx 0.22: ratio >= 0.85, 0 falls; Nav2 5 goals with the new limits:
   5/5). It runs only after 1-2 pass, under the lock.
4. **Decision:** only if 1-3 all pass do I *propose* raising robot.yaml command_limits (vx 0.22, vy 0.13, wz 0.8) and the Nav2
   limits. The user decides, and nothing is switched automatically. If anything fails, terrain_dr2 15M stays, and the failure is
   reported with the criterion that failed.

## Readiness: what must exist before a training pack makes sense (not built yet)

| prerequisite | status |
|---|---|
| MJCF option: folded arm as WELDED bodies + payload at the gripper (speed_v1 `loads`; today `speed_sweep.py` uses a point mass) | DONE 05c522c (`build_mjcf(arm_load=)`; `payload_body` for the DR) |
| speed_v1 runner (C1-C9 from the yaml, seeds 10000+, baseline by the same runner) | DONE d1866cf (`rl/tools/speed_v1.py run / score`, `rl/speed_v1_score.py`; readings of the suite fixed before training) |
| training changes: command limits 0.25 / 0.15 / 0.9 + per-env curriculum, energy per metre, joint-speed and saturation penalties, speed-scaled air time, payload DR + 2 actor load inputs (zero-initialised) | DONE (this commit): `rl/configs/speed_v1.yaml` (first values, not tuned), `train.py --widen-from`; old configs bit-identical (env rollout hash, DR on / off) |
| validation selection script (rule 1) | DONE 4a46be2 / d1866cf (`speed_v1.py select`, seeds < 10000 only) |
| Vast box script (pack / box / unpack) like `vln_sft_vast.sh` | DONE (`scripts/gait_vast.sh`: CPU box >= 12 vCPU, the rl image's pins, probe -> hours / cost -> y/N); 409600-step smoke of `--widen-from` + speed_v1.yaml ran in the rl image (2 CPUs, 0.12 h) |

All of these are CPU work on the laptop, with tests first. *Estimate*: about a day. Training on a box without them would not
test the plan.

## Compute (estimates; the box probe measures before y/N)

- **CPU PPO (the current code):** throughput scales with vCPUs. Locally, 10 workers give ~2.0k samples/s. A 32-48 vCPU Vast
  box would give *~6-9k/s* (not measured), so a 40M fine-tune takes ~1.3-2 h of training. Any GPU class works, because the GPU is
  only used for the small MLP update. Cost at ~$0.3-0.5/h: about **$0.6-1.2**.
- **MJX:** first the 1-2 h throughput test of `mjx_throughput_plan.md` on the same box's GPU (~$0.4-0.8). Only if it shows
  >= 20k samples/s with < 5 % tripod speed difference would the training be ported to MJX. That port is a separate job.
