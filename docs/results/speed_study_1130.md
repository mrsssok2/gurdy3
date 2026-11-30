# Walking speed study 2026-11-30 (CPU only; analysis, nothing changed)

Question (user): can the hexapod walk faster? (1) what the current policy `terrain_dr2` 15M tracks in MuJoCo vs the Nav2 limits,
(2) the physical ceiling from robot.yaml, (3) a retrain plan. No limit, config or policy was changed.

## 1. What terrain_dr2 15M tracks (MuJoCo, measured)

`rl/tools/speed_sweep.py` (data `data/speed_sweep_1130/terrain_dr2_15M.json`): from rest, nominal physics (DR off), 16 s per
episode, mean over the last 8 s in the heading frame, 4 seeds per cell, 3 loads, 420 episodes, 101 s on 10 CPU workers (rl image,
under the GPU lock). Commands above the training range (vx 0.15 / vy 0.10 / wz 0.60 = robot.yaml `command_limits`) were sent
UNCLIPPED on purpose (the deployed `policy_runtime` clips them). Ratio = measured / commanded on the main axis; the 4 seeds agree
within 0.02 everywhere.

| forward vx (m/s) | 0.05 | 0.08 | 0.10 | 0.12 | **0.15** | 0.18 | 0.20 | 0.22 | 0.25 |
|---|---|---|---|---|---|---|---|---|---|
| ratio (no load) | 1.08 | 1.09 | 1.04 | 1.00 | **0.94** | 0.87 | 0.81 | 0.78 | 0.70 |
| measured (m/s) | 0.054 | 0.087 | 0.104 | 0.120 | **0.141** | 0.157 | 0.162 | 0.172 | 0.175 |

Backward: -0.10 1.08, -0.15 0.94, -0.20 0.78.

| lateral vy (m/s) | 0.04 | 0.06 | 0.08 | **0.10** | 0.12 | 0.15 | -0.06 | -0.10 | -0.15 |
|---|---|---|---|---|---|---|---|---|---|
| ratio | 1.09 | 1.15 | 1.12 | **1.07** | 1.01 | 0.90 | 1.18 | 1.03 | 0.81 |

| turn wz (rad/s) | 0.2 | 0.3 | 0.45 | **0.6** | 0.75 | 0.9 | 1.2 | -0.3 | -0.6 | -0.9 |
|---|---|---|---|---|---|---|---|---|---|---|
| ratio | 1.10 | 1.06 | 1.00 | **0.85** | 0.63 | 0.44 | 0.01 | 1.09 | 0.86 | 0.55 |

Mixed: (vx 0.15, wz 0.3) -> 0.139 / 0.304; (0.20, 0.3) -> 0.149 / 0.283; (0.15, 0.6) -> 0.111 / 0.49.

* **0 falls in all 420 episodes**, peak tilt <= 5.2 deg. Commands above the range are tracked worse, but the robot stays safe.
* **Forward speed plateaus at ~0.175 m/s**: asking for 0.25 gives 0.175. Torque-saturated steps rise from 2.5 % (0.15) to 6-7 % (>= 0.18).
* **Joint speed is already near the servo limit**: peak |q_dot| 5.5-5.9 rad/s (limit 6.0) already at 0.08 m/s. The policy's
  swing is fast at every speed, so it cannot speed up through cadence. A faster gait needs longer strides.
* **Loads**: folded arm (0.197 kg) and arm + 80 g (0.277 kg), modelled as a point mass at the arm's folded CoM (body z +0.125 m):
  every ratio within 0.01 of the unloaded robot, 0 falls. **The MuJoCo model misses the load effect seen in Gazebo**: forward error
  there was 10.2 / 12.9 / 14.0 % without arm / folded / +80 g (overnight_1127 block c). Likely causes are the arm's own bodies /
  controller or the sim-to-sim gap; not tested here.
* Low speeds overshoot by 4-18 % (heading-frame mean, from rest). Seen here; the cause was not examined.

### Compared with Nav2 / smoother / cmd_vel limits

MPPI (`vx_max 0.15, vy_max 0.10, wz_max 0.6`) and the velocity smoother (`max_velocity [0.15, 0.1, 0.6]`) are COPIED from
robot.yaml `command_limits` (`gurdy_navigation/footprint.py`), and `policy_runtime` clips to the same values. So Nav2 sits
exactly at the training range. It is not below what the policy tracks well, with two exceptions:

| axis | limit now | policy in MuJoCo | proposal (NOT applied) |
|---|---|---|---|
| vx | 0.15 | 0.94 at 0.15; above 0.15 small gains (0.18 -> 0.157 = +11 %) | keep 0.15 (no gain worth leaving the training range) |
| vy | 0.10 | 1.01 at 0.12, 0.90 at 0.15, 0 falls | 0.12 (+20 % lateral) after a Gazebo check, because it is out of the training range |
| wz | 0.6 | 0.85 at 0.6 (MPPI's model expects 0.6, gets 0.51) | 0.45 for accurate turns (1.00) or keep 0.6 and accept -15 %; Gazebo check first |

Raising robot.yaml limits also changes `policy_runtime`'s clip and the observation range, so it needs the Gazebo check.
**The mission speed is not set by these limits.** The effective fetch search speed is 0.034 m/s (median of 14 measured legs,
INC-20261129-10), and the VLN paths were 2.2x the reference: stops at every waypoint, turning in place, the collision monitor and
the shield (+35 % time) cost more than the 0.15 cap. Pass-through (VLN, default off) and fewer stops are cheaper speed gains than a new gait.

## 2. Physical ceiling from robot.yaml (estimate, not measured)

Geometry (computed from robot.yaml: coxa 0.05, femur 0.08, tibia 0.12, body height 0.11, nominal reach 0.14, hip yaw +-0.70 rad,
hip pitch -1.0..1.5, knee 0..2.4): horizontal reach from the hip-yaw axis 0.06-0.215 m.

* **Stride per stance, set by reach + hip-yaw limits**: forward 0.18 m (front / rear legs bind at +-0.09; middle legs 0.234),
  lateral 0.15 m (middle legs: +0.075 out / -0.139 in). Same-side feet sit 0.237 m apart, leaving 0.057 m at a 0.18 m stride
  (leg-segment clash not checked). The tripod gait caps the stride at 0.07 m (`gait.yaml max_stride`).
* **Torque**: tripod stance carries 3.08 kg on 3 legs = ~10 N per foot. Hip-pitch lever = foot distance from the pitch axis:
  0.09 m nominal -> 0.9 Nm (36 % of 2.5 Nm); 0.165 m at full reach -> 1.65 Nm static, ~2.5 Nm with a 1.5x dynamic peak = saturated.
  With +0.277 kg, +9 %. So a **usable stride is ~0.12-0.14 m** (lever <= 0.13 m).
* **Cadence, set by servo speed** (6 rad/s, torque-speed line tau_max = 2.5 (1 - v/6)): swing must move hip yaw ~0.9-1.0 rad
  (stride 0.13 at r 0.14) and lift / lower the femur ~2 x 0.44 rad (step height 0.04 m) in half a cycle (duty 0.5). At an average
  joint speed of 2-3 rad/s (peak 6 with PD lag), T_swing 0.33-0.5 s.
* **Ceiling**: v = stride / T_stance ~ 0.13 / (0.33-0.5) = **0.26-0.39 m/s forward** (ideal servo model). A realistic target with
  sim-to-sim margins is **0.22-0.25 m/s**, 1.5-1.7x today. Lateral ~0.2 m/s. Turning: foot arc 0.18 m at radius 0.23-0.285 ->
  ~0.6 rad per stance -> 1.2-1.8 rad/s ideal, ~0.9 realistic. Froude number at 0.3 m/s = 0.08: still a statically stable gait.
* These are bounds from datasheet-class servo values (robot.yaml), not a measured robot.

## 3. Retrain plan (proposal only; nothing started)

**Held-out test, committed BEFORE any training (hash recorded, never tuned on):** `rl/eval` speed suite with the
* command grid vx 0.05-0.25, vy 0.04-0.18, wz 0.2-1.0, mixed vx+wz;
* loads none / folded arm / arm + 80 g, with the arm as REAL welded bodies in the MJCF (see the load finding above);
* terrains slopes 8 / 12 deg, rough 2 cm, steps 3 cm, and DR scenarios latency_18ms, soft_contact, weak_motors, heavy,
  target_offset;
* seeds 10000+ (never used in training).

Pass criteria, fixed in the same commit:
* at vx 0.22: ratio 0.9-1.1 and 0 falls (nominal), <= 1 % falls (DR scenarios);
* <= 0.15 m/s: error within 2 points of terrain_dr2;
* slopes 12 deg success >= terrain_dr2's own value on the same seeds - 3 points;
* start gate 0/144 failures;
* CoT at 0.15 <= 1.1x terrain_dr2;
* then a Gazebo lab4 check (0.22 m/s, arm folded): error <= 15 points, 0 falls.

**Training (fine-tune from terrain_dr2 15M, same actor inputs + optional load flags):**
* Commands: limits vx 0.25 / vy 0.15 / wz 0.9 (deploy 0.22 / 0.13 / 0.8), widened by a per-env curriculum (0.15 -> 0.25 as error < 0.35).
* Reward:
  * keep the dominant relative tracking term;
  * energy per metre instead of per second (power / (m g max(v, 0.05))), so walking fast is not penalised;
  * soft penalties for |q_dot| > 0.9 x 6 rad/s and torque saturation;
  * air-time target scaled with speed;
  * stride encouraged by a foot-travel term, because cadence is already maxed (finding 1).
* Load-aware (the ROADMAP 'load-aware gait'): MJCF with the folded arm as welded bodies + payload 0-0.35 kg at the gripper;
  DR also on payload CoM height. Actor input + 2 values (arm folded / holding mass from `hold_check`), new weights zero-initialised
  so the start equals terrain_dr2. The critic keeps the privileged payload.
* DR: today's set + effort_scale down to 0.8 (fast gaits run near saturation) + the Gazebo-gap scenarios in training.

**Compute estimate** (from measured local throughput: terrain training ~2.0k samples/s on 10 local workers (CLAUDE.md 2.8) -> 15M ~2.1 h at
that rate; leg_failure 30M took ~3.9 h):
* Local CPU: 40M fine-tune ~5.5-6 h overnight. **This is the recommended path.**
* GPU (Colab / TIR): PPO with a small MLP on CPU MuJoCo is simulation-bound; a GPU adds ~nothing. Colab's 2 vCPUs would run
  ~0.3-0.4k samples/s -> 40M in ~28-37 h (not viable). A TIR node pays for the vCPU count, not the GPU: 16 vCPUs ~ local speed.
  The estimate scales linearly with cores and is not measured.
* GPU pays off only with MJX (JAX MuJoCo on the GPU, ROADMAP 2.6, never done). Its throughput is unmeasured, so no hour estimate:
  a 1-2 h spike would measure it first.

**Order:**
1. Commit the held-out suite + criteria.
2. MJCF folded arm + check that the load effect appears (compare with the Gazebo 10 / 13 / 14 %).
3. Fine-tune.
4. Eval.
5. Gazebo.
6. Only then raise robot.yaml / Nav2 limits.
