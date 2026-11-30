# MJX throughput test plan (2026-11-30, plan only; nothing run)

Why: the faster-gait retrain (`speed_study_1130.md` section 3) is simulation-bound. CPU MuJoCo trains at ~2.0k samples/s locally
(10 workers), and a GPU does not help unless the SIMULATION runs on it (MJX = MuJoCo in JAX). The MJX throughput was never measured
(ROADMAP 2.6), so there is no GPU-hour estimate until this test runs.

Question: samples/s of OUR robot model in MJX on the RTX 4050 (6 GB, local, under the GPU lock) and on a Colab T4, against CPU 2.0k/s.

Steps (one session, ~1-2 h GPU each):
1. **Model compatibility**: load `sim_mujoco` MJCF (`python3 -m sim_mujoco.mjcf`) with `mujoco.mjx.put_model`. List what MJX rejects
   or does differently: foot spheres vs plane / heightfield, joint damping, actuator forcerange / affine bias, solref per geom.
   Pin mujoco-mjx to the mujoco version in the rl image (3.3.0). Flat floor only if the heightfield is not supported.
2. **Raw physics**: batch B = 256 / 1024 / 4096 / 8192 envs, random targets through the same PD (500 Hz, 10 substeps per 50 Hz
   policy step), `jax.jit(jax.vmap(step))`. Measure policy steps/s after warm-up (exclude compile time, report it), peak VRAM.
3. **Env cost**: add the observation (3-frame history), reward, resets; measure again at the best B.
4. **Parity**: 1 s rollouts of the same 20 action sequences in CPU MuJoCo vs MJX: body pose / joint angle error (report max), and the
   tripod gait's forward speed at vx 0.10 in both.
5. **PPO loop**: a JAX PPO (Brax-style) at the best B for 5 min: samples/s including the update.

Decision rule (fixed now):
* >= 20k samples/s (10x CPU) with parity error small enough that tripod speed differs < 5 %: port the faster-gait training to MJX.
* 5-20k/s: optional, only if the CPU plan is too slow.
* < 5k/s or parity off: stay on CPU (local overnight ~6 h for 40M).

Colab / TIR: same script. A T4 has 16 GB but slower FP32 than a 4050 for small batches; report both. Nothing runs on Colab without the
user. The test result goes into `docs/results/mjx_throughput.md` with the exact versions.
