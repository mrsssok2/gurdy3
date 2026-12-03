# VLA laptop inference check (rule 4 of `vla_plan.md`): plan and pass rule, fixed BEFORE the run (2026-12-03)

**Gate:** this check must PASS before any VLA eval (user, 2026-12-03).

**What runs:** `scripts/vla_infer_check.sh run`, queued behind Gurdy 4.0's batch.
1. Yield to other projects' waiting jobs, then the quiet gate (lock free, load1 < 8 for 5 min).
2. Take the GPU lock for the whole check.
3. Start the runtime set: `FETCH=true scripts/start_web_robot.sh` = Gazebo lab4_fetch with the arm, MoveIt, Nav2, policy, detector
   det_v32_s on CUDA, the agent, and **gurdy-sft-400 on the GPU** (verified from inside the agent container before READY).
4. Measure 60 s of baseline.
5. While an LLM request goes out every 5 s (same num_ctx as the loaded model, so no reload), the VLA container
   (`gurdy3/vla:cuda` = gurdy2/vision:cuda + LeRobot 0.4.2 [smolvla]) runs `scripts/vla_infer_check.py` with the **base checkpoint
   `lerobot/smolvla_base`** (same architecture as the fine-tune, so the same compute) on random inputs shaped like ours: 2 cameras
   240x320, the 6-value state, the task text. The bf16 run (primary) comes first, then fp32 (information only).
6. Whole-GPU memory is sampled every 1 s on the host (nvidia-smi `memory.used`; WSL shows no per-process numbers).
7. Stop the stack and write the verdict (`scripts/vla_infer_verdict.py`).

**Pass rule (all of them, bf16):**
1. **Full inference p95 <= 100 ms** over 100 calls. Each call computes a NEW action chunk, including the preprocessor (normalisation
   + tokenizer), so even a chunk-boundary step fits in one 10 Hz control period without async inference. The amortised
   `select_action` rate (action queue) is reported but is NOT the criterion.
2. **Peak whole-GPU memory <= 5120 MiB** during the bf16 run (runtime set + VLA together; the Phase 5 budget rule).
3. The runtime set is **still up** after the bf16 run (agent container running). Otherwise the result is FAIL, not pass.

**Rules for the verdict:**
- Missing data = FAIL.
- The fp32 numbers cannot change the verdict. A trained VLA would then have to run in bf16. If bf16 passes and fp32 fails, it
  runs in bf16.
- **Single run:** a FAIL from the VLA side means no VLA eval on the laptop. The user decides the next step (ACT fallback,
  vla_plan.md).
- If the failure is clearly infrastructure (stack never READY, lock problem), it is NOT a verdict; it is re-run.

**Not measured:** Gazebo RTF during the check (reported only if visible in the stack log), real-robot latency (sim only).


## Camera mapping (2026-12-03, INC-20261203-05)
The vla_v1 dataset names its cameras `observation.images.body` / `observation.images.wrist`; `lerobot/smolvla_base` expects
`observation.images.camera1/2/3`. The first box probe failed on the names; the box run (training started 05:31 UTC, probe 5.2 h /
$1.96 projected) uses `--rename_map '{"observation.images.body": "observation.images.camera1", "observation.images.wrist":
"observation.images.camera2"}'`. The ONE source of this map is `gurdy_core.vla_export.CAMERA_MAP` (+ `to_policy_keys()`):
`scripts/vla_vast.sh` defaults RENAME_MAP to it and returns `rename_map.json`, the laptop inference check feeds its 2 random
images as body -> camera1, wrist -> camera2 (pass rule unchanged), and the VLA eval / ROS runtime (not written yet) must use
`to_policy_keys()` too (refuses a camera that is not a policy input). camera3 stays unused.
