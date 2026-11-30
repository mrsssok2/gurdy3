"""Speed sweep (2026-11-30, analysis only): which forward / lateral / turn speeds a walking policy TRACKS in MuJoCo, from rest,
nominal physics (DR off), with three body loads:
  none    : the walking robot as trained
  arm     : + folded arm 0.197 kg, CoM at body (0.004, 0, 0.125) m   (gurdy_core.arm, folded pose, arm.yaml masses)
  arm80   : + folded arm holding 80 g = 0.277 kg, CoM at (0.039, 0, 0.125) m
The load is a point mass merged into base_link (mass, CoM incl. height, parallel-axis inertia): the arm's own joints / links are NOT
simulated (no arm dynamics, no arm-leg contact). Commands above the training range (robot.yaml command_limits vx 0.15, vy 0.10,
wz 0.60) are fed to the policy UNCLIPPED here (the deployed policy_runtime clips them): out-of-distribution inputs, measured on purpose.

Per cell: SEEDS episodes of T_TOTAL s from rest; mean over the last T_AVG s in the heading frame (world displacement rotated by yaw);
ratio = main-axis speed / command; off-axis drift; fall; peak tilt; actuator saturation (fraction of steps with any |tau| >= 0.98 limit);
peak |joint speed| / velocity limit.

    python3 rl/tools/speed_sweep.py --policy terrain_dr2:latest [--seeds 4] [--workers 10] [--out FILE.json]
"""
import argparse
import json
import multiprocessing as mp
import os
import sys
import time

import numpy as np

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, HERE)
from eval import Controller, _env, resolve                      # noqa: E402
from gurdy_core.experiments import quat_to_rpy                  # noqa: E402

LOADS = {"none": (0.0, (0.0, 0.0, 0.0)), "arm": (0.197, (0.004, 0.0, 0.125)), "arm80": (0.277, (0.039, 0.0, 0.125))}
VX = [0.05, 0.08, 0.10, 0.12, 0.15, 0.18, 0.20, 0.22, 0.25, -0.10, -0.15, -0.20]
VY = [0.04, 0.06, 0.08, 0.10, 0.12, 0.15, -0.06, -0.10, -0.15]
WZ = [0.2, 0.3, 0.45, 0.6, 0.75, 0.9, 1.2, -0.3, -0.6, -0.9]
MIXED = [(0.10, 0.0, 0.3), (0.15, 0.0, 0.3), (0.20, 0.0, 0.3), (0.15, 0.0, 0.6)]
T_TOTAL, T_AVG = 16.0, 8.0


def commands():
    out = [(v, 0.0, 0.0) for v in VX] + [(0.0, v, 0.0) for v in VY] + [(0.0, 0.0, w) for w in WZ]
    return out + MIXED


def add_load(env, kg, com):
    if kg <= 0:
        return
    m, b = env.model, 1                                      # body 1 = base_link
    m0, c0 = m.body_mass[b], m.body_ipos[b].copy()
    c = np.asarray(com, float)
    M = m0 + kg
    cn = (m0 * c0 + kg * c) / M
    # inertia about the new CoM (diagonal approx.): body part shifted + point mass
    d0, d1 = c0 - cn, c - cn
    shift = lambda mass, d: mass * np.array([d[1] ** 2 + d[2] ** 2, d[0] ** 2 + d[2] ** 2, d[0] ** 2 + d[1] ** 2])  # noqa: E731
    m.body_inertia[b] = m.body_inertia[b] + shift(m0, d0) + shift(kg, d1)
    m.body_mass[b], m.body_ipos[b] = M, cn


def job(args):
    spec, cfg, load, cmd, seed = args
    ctl = Controller(spec)
    env = _env(cfg, T_TOTAL + 1, fixed=True, obs_mode=ctl.obs_mode)
    obs, _ = env.reset(seed=seed, options={"command": np.asarray(cmd, float)})
    add_load(env, *LOADS[load])
    ctl.reset(env)
    m = env.model
    tau_lim = m.actuator_forcerange[:, 1].copy()
    pose, tilt, sat, qd_max = [], 0.0, 0, 0.0
    term = False
    while env.steps * env.policy_dt < T_TOTAL - 1e-9:
        obs, _, term, _, info = env.step(ctl.act(obs, env))
        d = env.data
        roll, pitch, _ = quat_to_rpy(*[np.array([x]) for x in d.qpos[3:7]])
        tilt = max(tilt, float(np.degrees(np.hypot(roll[0], pitch[0]))))
        sat += int(np.any(np.abs(d.actuator_force) >= 0.98 * tau_lim))
        qd_max = max(qd_max, float(np.max(np.abs(d.qvel[env.vadr]))))
        if env.steps * env.policy_dt > T_TOTAL - T_AVG:
            pose.append(d.qpos[:7].copy())
        if term:
            break
    n = env.steps
    res = {"load": load, "cmd": list(cmd), "seed": seed, "fell": bool(term), "tilt_max_deg": round(tilt, 1),
           "sat_frac": round(sat / max(n, 1), 3), "qd_max": round(qd_max, 2)}
    if term or len(pose) < 10:
        return res
    pose = np.array(pose)
    _, _, yaw = quat_to_rpy(pose[:, 3], pose[:, 4], pose[:, 5], pose[:, 6])
    yaw = np.unwrap(yaw)
    dxy = np.diff(pose[:, :2], axis=0)
    c, s = np.cos(yaw[:-1]), np.sin(yaw[:-1])
    dt = env.policy_dt * len(dxy)
    res["vel"] = [float(np.sum(c * dxy[:, 0] + s * dxy[:, 1]) / dt), float(np.sum(-s * dxy[:, 0] + c * dxy[:, 1]) / dt),
                  float((yaw[-1] - yaw[0]) / dt)]
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--policy", default="terrain_dr2:latest")
    ap.add_argument("--seeds", type=int, default=4)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--loads", nargs="+", default=list(LOADS))
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    _, path, cfg = resolve(a.policy)
    jobs = [(path, cfg, ld, c, s) for ld in a.loads for c in commands() for s in range(a.seeds)]
    t0 = time.time()
    with mp.get_context("forkserver").Pool(a.workers) as pool:
        rows = pool.map(job, jobs, chunksize=1)
    out = {"policy": a.policy, "checkpoint": path, "seeds": a.seeds, "t_total": T_TOTAL, "t_avg": T_AVG, "loads": LOADS,
           "wall_s": round(time.time() - t0, 1), "rows": rows}
    txt = json.dumps(out)
    if a.out:
        open(a.out, "w").write(txt)
    print(f"{len(rows)} episodes in {out['wall_s']} s")


if __name__ == "__main__":
    main()
