"""Faster gait v1 runner (prerequisite 2): runs the speed_v1 cells in MuJoCo and scores them with rl/speed_v1_score.py.

  python3 rl/tools/speed_v1.py run --policy terrain_dr2:latest --split heldout --out base.json          # baseline, held-out seeds
  python3 rl/tools/speed_v1.py run --policy RUN:STEP --split validation --n-seeds 100 --parts command --out val.json
  python3 rl/tools/speed_v1.py score --cand cand.json --base base.json [--out verdict.json]
  python3 rl/tools/speed_v1.py select val_ck5.json val_ck10.json ...                           # rule 1: the ONE checkpoint

Splits: heldout = the yaml's seeds (10000.., n 20) and every part; validation = seeds 0..n-1 (n <= 100, NEVER >= 10000), used only
for checkpoint selection. Parts: command (forward / lateral / turn / mixed x loads), scenario, terrain, start (144-start gate).
Protocol (yaml 'protocol', as rl/tools/speed_sweep.py): from rest, 16 s, mean over the last 8 s in the heading frame, DR off except
the named scenario, commands fed unclipped. Loads = the folded arm as WELDED bodies (envs.GurdyEnv arm_load -> sim_mujoco.build_mjcf),
not a point mass. CoT = energy / (m g path) with m incl. the load. Start gate at the NEW limits: the 6 large starts scaled by
new / old limit (vx 0.10 -> 0.167, vy 0.08 -> 0.12, wz 0.3 -> 0.45), small starts unchanged (reading fixed 2026-12-03, before training).
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import os
import sys
import time

import numpy as np
import yaml

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, HERE)
import speed_v1_score as S                                       # noqa: E402

SUITE_PATH = os.path.join(HERE, "heldout", "speed_v1.yaml")
OLD_LIMITS = (0.15, 0.10, 0.6)
LOAD_CFG = {"none": None, "arm_folded": {"pose": "folded", "payload_kg": 0.0}, "arm_80g": {"pose": "folded", "payload_kg": 0.08}}
SCENARIO_LOADS = ("none", "arm_80g")
TERRAIN_LOADS = ("none", "arm_folded")


def suite():
    with open(SUITE_PATH) as f:
        return yaml.safe_load(f)


def seeds_for(split, su, n=None):
    if split == "heldout":
        f, k = su["seeds"]["first"], su["seeds"]["n"]
        return list(range(f, f + k))
    n = 20 if n is None else int(n)
    if not 0 < n <= 100:
        raise ValueError("validation seeds: 1..100")
    return list(range(n))                                         # 0..n-1 < 10000: never a held-out seed


def load_cfg(name, su):
    spec = su["loads"][name]
    if not spec:
        return None
    return {"pose": spec.get("arm", "folded"), "payload_kg": float(spec.get("payload_kg", 0.0))}


def new_start_cmds():
    from eval import START_CMDS                                   # noqa: WPS433
    scale = np.array(S.NEW_LIMITS) / np.array(OLD_LIMITS)
    out = {}
    for k, (cmd, before) in START_CMDS.items():
        c = np.array(cmd, float)
        out[k] = (tuple((c * scale).round(4)) if k[0] in "+-" else tuple(c), tuple(before))
    return out


TRAIN_ONLY_KEYS = ("arm_dr", "command_curriculum", "command_limits")


def eval_cfg(cfg, arm_load):
    """The run's config for EVALUATION: its policy inputs (obs layout incl. load_inputs) stay, the training-only keys go
    (arm_dr: loads are explicit here; command_curriculum / command_limits: every policy sees the SAME command distribution, the
    baseline's default one, in the terrain cells). Fixed 2026-12-03 after training, BEFORE any validation / held-out number
    (bug: the runner had only ever run the baseline, which has none of these keys; the first candidate smoke failed on arm_dr)."""
    env = {k: v for k, v in cfg["env"].items() if k not in TRAIN_ONLY_KEYS}
    return {**cfg, "env": {**env, "arm_load": arm_load}}


def _env(cfg, episode_s, arm_load, scenario=None, terrain=None, obs_mode="flat"):
    import eval as E                                              # noqa: WPS433
    env = E._env(eval_cfg(cfg, arm_load), episode_s, fixed=True, obs_mode=obs_mode,
                 scenario=scenario, terrain=terrain)
    return env


def episode(args):
    """One from-rest episode: (kind, policy path, cfg, load name, arm_load, cmd, seed, scenario, protocol) -> row."""
    kind, path, cfg, load, arm_load, cmd, seed, scenario, proto = args
    from eval import Controller                                   # noqa: WPS433
    from gurdy_core.experiments import quat_to_rpy
    ctl = Controller(path)
    T, A = float(proto["episode_s"]), float(proto["average_last_s"])
    env = _env(cfg, T + 1, arm_load, scenario=scenario, obs_mode=ctl.obs_mode)
    obs, _ = env.reset(seed=seed, options={"command": np.asarray(cmd, float)})
    ctl.reset(env)
    tau_lim = env.model.actuator_forcerange[:, 1].copy()
    pose, sat, energy, path_m, term = [], 0, 0.0, 0.0, False
    prev = env.data.qpos[:2].copy()
    while env.steps * env.policy_dt < T - 1e-9:
        obs, _, term, _, info = env.step(ctl.act(obs, env))
        d = env.data
        sat += int(np.any(np.abs(d.actuator_force) >= 0.98 * tau_lim))
        energy += info["energy_J"]
        path_m += float(np.linalg.norm(d.qpos[:2] - prev)); prev = d.qpos[:2].copy()
        if env.steps * env.policy_dt > T - A:
            pose.append(d.qpos[:7].copy())
        if term:
            break
    mass = float(np.sum(env.model.body_mass))
    g = float(-env.model.opt.gravity[2])
    row = {"kind": kind, "load": load, "cmd": [float(c) for c in cmd], "seed": int(seed), "fell": bool(term),
           "sat_frac": round(sat / max(env.steps, 1), 4), "energy_J": round(energy, 3), "path_m": round(path_m, 4),
           "cot": round(energy / (mass * g * path_m), 4) if path_m > 0.05 and not term else None, "vel": None}
    if scenario:
        row["scenario"] = scenario
    if term or len(pose) < 10:
        return row
    p = np.array(pose)
    _, _, yaw = quat_to_rpy(p[:, 3], p[:, 4], p[:, 5], p[:, 6])
    yaw = np.unwrap(yaw)
    dxy = np.diff(p[:, :2], axis=0)
    c, s = np.cos(yaw[:-1]), np.sin(yaw[:-1])
    dt = env.policy_dt * len(dxy)
    row["vel"] = [float(np.sum(c * dxy[:, 0] + s * dxy[:, 1]) / dt), float(np.sum(-s * dxy[:, 0] + c * dxy[:, 1]) / dt),
                  float((yaw[-1] - yaw[0]) / dt)]
    return row


def terrain_job(args):
    """Training-distribution episodes on one terrain cell with one load (as eval.run_episodes) -> (key, success fraction)."""
    path, cfg, load, arm_load, ttype, level, seeds = args
    import eval as E                                              # noqa: WPS433
    ctl = E.Controller(path)
    env = E._env(eval_cfg(cfg, arm_load), cfg["env"]["episode_s"], fixed=False,
                 obs_mode=ctl.obs_mode, terrain={"type": ttype, "value": level})
    lim = env.cmd_lim
    ok = 0
    for seed in seeds:
        obs, _ = env.reset(seed=seed)
        ctl.reset(env)
        vels, cmds, done, term = [], [], False, False
        while not done:
            cmd = env.command.copy()
            obs, _, term, trunc, info = env.step(ctl.act(obs, env))
            vels.append([*info["body_vel"][:2], info["yaw_rate"]]); cmds.append(cmd)
            done = term or trunc
        vels, cmds = np.array(vels), np.array(cmds)
        errs, w = [], env.cmd_steps
        for k in range(0, len(cmds) - w + 1, w):
            c = cmds[k]
            if not np.any(np.abs(c) > 1e-6) or not np.allclose(cmds[k:k + w], c):
                continue
            v = vels[k + int(1.0 / env.policy_dt):k + w].mean(axis=0)
            errs.append(float(np.linalg.norm((v - c) / lim) / np.linalg.norm(c / lim)))
        ok += int(not term and (np.mean(errs) if errs else 1.0) < E.SUCCESS_ERROR)
    return [load, ttype, float(level)], ok / len(seeds)


def start_job(args):
    path, cfg, name, cmd, before = args
    import eval as E                                              # noqa: WPS433
    c, b = np.array(cmd, float), np.array(before, float)
    axis = int(np.argmax(np.abs(c)))
    ctl = E.Controller(path)
    ratios = []
    for d in E.START_DELAYS:
        env = E._env(eval_cfg(cfg, None), 12.0, fixed=True, obs_mode=ctl.obs_mode)
        obs, _ = env.reset(seed=0, options={"command": (0, 0, 0)})
        ctl.reset(env)
        vel = []
        while env.steps * env.policy_dt < 2.0 + d + 8.0 - 1e-9:
            t = env.steps * env.policy_dt
            env.command = c if t >= 2.0 + d - 1e-9 else b
            obs, _, term, _, info = env.step(ctl.act(obs, env))
            if t >= 2.0 + d + 3.0:
                vel.append([*info["body_vel"][:2], info["yaw_rate"]][axis])
            if term:
                break
        ratios.append(float(np.mean(vel) / c[axis]) if vel else 0.0)
    return name, int(sum(v < 0.2 for v in ratios))


def plan_jobs(su, path, cfg, split, seeds, parts, selection_only=False):
    proto = su["protocol"]
    jobs = {"command": [], "scenario": [], "terrain": [], "start": []}
    cmds = [tuple(c) for k in ("forward", "lateral", "turn", "mixed") for c in su["commands"][k]]
    if selection_only:                                            # rule 1 uses only these cells (validation runs)
        cmds = [c for c in cmds if S._key(c) in {S._key(x) for x in S.SELECTION_CMDS}]
    if "command" in parts:
        jobs["command"] = [("command", path, cfg, ld, load_cfg(ld, su), c, s, None, proto) for ld in su["loads"] for c in cmds
                           for s in seeds]
    if "scenario" in parts:
        jobs["scenario"] = [("scenario", path, cfg, ld, load_cfg(ld, su), tuple(c), s, sc, proto) for sc in su["scenarios"]["names"]
                            for c in su["scenarios"]["commands"] for ld in SCENARIO_LOADS for s in seeds]
    if "terrain" in parts:
        jobs["terrain"] = [(path, cfg, ld, load_cfg(ld, su), t, lv, seeds) for ld in TERRAIN_LOADS
                           for t, lvs in su["terrain"]["cells"].items() for lv in lvs]
    if "start" in parts:
        jobs["start"] = [(path, cfg, n, c, b) for n, (c, b) in new_start_cmds().items()]
    return jobs


def run(a):
    import eval as E                                              # noqa: WPS433
    su = suite()
    seeds = seeds_for(a.split, su, a.n_seeds)
    _, path, cfg = E.resolve(a.policy)
    parts = a.parts or (["command", "scenario", "terrain", "start"] if a.split == "heldout" else ["command", "start"])
    if a.selection_only and a.split != "validation":
        raise SystemExit("--selection-only is for validation runs only")
    jobs = plan_jobs(su, path, cfg, a.split, seeds, parts, a.selection_only)
    t0 = time.time()
    out = {"policy": a.policy, "checkpoint": path, "split": a.split, "seeds": [seeds[0], seeds[-1]], "parts": parts,
           "suite_sha256": __import__("hashlib").sha256(open(SUITE_PATH, "rb").read()).hexdigest(), "rows": [], "terrain": {},
           "failed_starts": None}
    with mp.get_context("forkserver").Pool(a.workers) as pool:
        out["rows"] = pool.map(episode, jobs["command"] + jobs["scenario"], chunksize=1)
        if jobs["terrain"]:
            out["terrain_list"] = pool.map(terrain_job, jobs["terrain"], chunksize=1)
        if jobs["start"]:
            st = pool.map(start_job, jobs["start"], chunksize=1)
            out["start_per_command"] = dict(st)
            out["failed_starts"] = int(sum(v for _, v in st))
    out["wall_s"] = round(time.time() - t0, 1)
    with open(a.out, "w") as f:
        json.dump(out, f)
    print(f"{len(out['rows'])} episodes, failed starts {out['failed_starts']}, {out['wall_s']} s -> {a.out}")


def _load_result(p):
    with open(p) as f:
        d = json.load(f)
    d["terrain"] = {tuple(k): v for k, v in d.get("terrain_list", [])}
    return d


def score(a):
    su = suite()
    cand, base = _load_result(a.cand), _load_result(a.base)
    for d in (cand, base):
        if d["split"] != "heldout":
            raise SystemExit("score: both results must be held-out runs")
    if cand["seeds"] != base["seeds"]:
        raise SystemExit("score: candidate and baseline must use the same seeds")
    v = S.score(cand, base, su)
    v.update({"candidate": cand["policy"], "baseline": base["policy"]})
    txt = json.dumps(v, indent=1, default=str)
    if a.out:
        with open(a.out, "w") as f:
            f.write(txt)
    print(("PASS" if v["pass"] else "FAIL") + " " + ", ".join(f"{c['criterion']} {'ok' if c['pass'] else 'FAIL'}" for c in v["criteria"]))


def select(a):
    cands = {}
    for p in a.files:
        d = _load_result(p)
        if d["split"] != "validation":
            raise SystemExit(f"select: {p} is not a validation run")
        step = int(str(d["policy"]).rsplit(":", 1)[-1]) if str(d["policy"]).rsplit(":", 1)[-1].isdigit() else -1
        cands[d["policy"]] = {"step": step, "failed_starts": d.get("failed_starts"), "rows": d["rows"]}
    best = S.select(cands)
    for n, c in sorted(cands.items(), key=lambda kv: kv[1]["step"]):
        print(f"{n}: failed starts {c['failed_starts']}, selection error {S.selection_error(c['rows'])}")
    print(f"SELECTED: {best}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--policy", required=True)
    r.add_argument("--split", choices=["heldout", "validation"], required=True)
    r.add_argument("--n-seeds", type=int, default=None)
    r.add_argument("--parts", nargs="+", choices=["command", "scenario", "terrain", "start"])
    r.add_argument("--workers", type=int, default=10)
    r.add_argument("--selection-only", action="store_true", help="validation: only the rule-1 cells (S.SELECTION_CMDS x loads)")
    r.add_argument("--out", required=True)
    s = sub.add_parser("score")
    s.add_argument("--cand", required=True); s.add_argument("--base", required=True); s.add_argument("--out", default="")
    c = sub.add_parser("select")
    c.add_argument("files", nargs="+")
    a = ap.parse_args(argv)
    {"run": run, "score": score, "select": select}[a.cmd](a)


if __name__ == "__main__":
    main()
