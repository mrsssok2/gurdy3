"""Faster gait v1: pure scoring of the held-out speed suite (rl/heldout/speed_v1.yaml, criteria C1-C9) and of the validation
selection (docs/results/speed_gait_v1_plan.md, rule 1). No MuJoCo here: rows come from rl/tools/speed_v1.py.

READINGS of the suite text, fixed 2026-12-03 BEFORE any faster-gait training or held-out run (the yaml stays the authority;
these only pin down what it leaves open; changes later only for bugs, recorded with the reason):
  main axis        the command component with the largest |c| / new limit (vx 0.25, vy 0.15, wz 0.9); ties -> vx, vy, wz order.
                   For every cell in the suite this is vx for forward / mixed, vy for lateral, wz for turn.
  ratio            per episode: measured / commanded on the main axis (mean over the last average_last_s, heading frame);
                   a cell's ratio = the MEAN over its non-fallen seeds; a cell whose seeds all fell has ratio None (= fails).
  C1-C3 'loads: all'   every load (none / arm_folded / arm_80g) separately: ratio in the band AND 0 falls.
  C4               every command with |vx| <= 0.15, |vy| <= 0.10, |wz| <= 0.6 (forward, lateral, turn, mixed), every load:
                   |ratio - 1| <= baseline |ratio - 1| + 0.02 and 0 falls (the baseline's own cell, same seeds).
  C5               every scenario x target command x load (none, arm_80g): falls <= 1 of the seeds and ratio >= 0.85.
  C6               every terrain cell x load (none, arm_folded): success % >= baseline success % - 3 points.
  C7               0 failed starts in the 144-start gate (at the new command limits).
  C8               CoT at (0.15, 0, 0): mean over seeds, EVERY load: <= 1.10 x the baseline's (same load).
  C9               at (0.22, 0, 0): mean over seeds of the saturation fraction, EVERY load: <= 0.10.
"""
from __future__ import annotations

import math

NEW_LIMITS = (0.25, 0.15, 0.9)
HELDOUT_FIRST_SEED = 10000
TARGETS = {"C1_forward_target": ((0.22, 0.0, 0.0), (0.90, 1.10)),
           "C2_lateral_target": ((0.0, 0.13, 0.0), (0.85, 1.15)),
           "C3_turn_target": ((0.0, 0.0, 0.8), (0.85, 1.15))}
SELECTION_CMDS = [(0.22, 0.0, 0.0), (0.0, 0.13, 0.0), (0.0, 0.0, 0.8)]


def main_axis(cmd) -> int:
    s = [abs(c) / lim for c, lim in zip(cmd, NEW_LIMITS)]
    return max(range(3), key=lambda i: (s[i], -i))


def episode_ratio(row):
    if row.get("fell") or row.get("vel") is None:
        return None
    i = main_axis(row["cmd"])
    return row["vel"][i] / row["cmd"][i]


def _key(cmd):
    return tuple(round(float(c), 4) for c in cmd)


def cells(rows, **match):
    """Group rows (optionally only those with row[k] == v for every match item) by (load, command)."""
    out = {}
    for r in rows:
        if any(r.get(k) != v for k, v in match.items()):
            continue
        out.setdefault((r["load"], _key(r["cmd"])), []).append(r)
    return out


def cell_stats(rs) -> dict:
    ratios = [x for x in (episode_ratio(r) for r in rs) if x is not None]
    falls = sum(bool(r.get("fell")) for r in rs)
    mean = lambda k: (sum(r[k] for r in rs if r.get(k) is not None) / max(1, sum(r.get(k) is not None for r in rs))  # noqa: E731
                      if any(r.get(k) is not None for r in rs) else None)
    return {"n": len(rs), "falls": falls, "ratio": sum(ratios) / len(ratios) if ratios else None,
            "cot": mean("cot"), "sat": mean("sat_frac")}


def _res(name, fails, checked):
    return {"criterion": name, "pass": checked > 0 and not fails, "checked": checked, "fails": fails[:20], "n_fails": len(fails)}


def c_targets(rows, loads) -> list[dict]:
    out = []
    by = cells(rows, kind="command")
    for name, (cmd, (lo, hi)) in TARGETS.items():
        fails, checked = [], 0
        for ld in loads:
            rs = by.get((ld, _key(cmd)))
            if not rs:
                fails.append(f"{ld}: no data"); continue
            s = cell_stats(rs); checked += 1
            if s["falls"] or s["ratio"] is None or not lo <= s["ratio"] <= hi:
                fails.append(f"{ld}: ratio {s['ratio'] if s['ratio'] is None else round(s['ratio'], 3)}, falls {s['falls']}")
        out.append(_res(name, fails, checked))
    return out


def in_c4(cmd) -> bool:
    return abs(cmd[0]) <= 0.15 + 1e-9 and abs(cmd[1]) <= 0.10 + 1e-9 and abs(cmd[2]) <= 0.6 + 1e-9


def c4(rows, base_rows, loads) -> dict:
    cand, base = cells(rows, kind="command"), cells(base_rows, kind="command")
    fails, checked = [], 0
    for (ld, cmd), rs in sorted(cand.items()):
        if ld not in loads or not in_c4(cmd):
            continue
        s = cell_stats(rs); b = base.get((ld, cmd)); checked += 1
        bs = cell_stats(b) if b else None
        if bs is None or bs["ratio"] is None:
            fails.append(f"{ld} {cmd}: no baseline"); continue
        if s["falls"] or s["ratio"] is None or abs(s["ratio"] - 1) > abs(bs["ratio"] - 1) + 0.02:
            fails.append(f"{ld} {cmd}: ratio {s['ratio']} vs base {round(bs['ratio'], 3)}, falls {s['falls']}")
    return _res("C4_no_regression", fails, checked)


def c5(rows, scenarios, commands, loads=("none", "arm_80g")) -> dict:
    fails, checked = [], 0
    for sc in scenarios:
        by = cells(rows, kind="scenario", scenario=sc)
        for ld in loads:
            for cmd in commands:
                rs = by.get((ld, _key(cmd)))
                if not rs:
                    fails.append(f"{sc} {ld} {cmd}: no data"); continue
                s = cell_stats(rs); checked += 1
                if s["falls"] > 1 or s["ratio"] is None or s["ratio"] < 0.85:
                    fails.append(f"{sc} {ld} {cmd}: falls {s['falls']}/{s['n']}, ratio {s['ratio']}")
    return _res("C5_robust", fails, checked)


def c6(terrain, base_terrain) -> dict:
    """terrain / base_terrain: {(load, type, level): success fraction 0..1}."""
    fails, checked = [], 0
    for k, v in sorted(terrain.items()):
        b = base_terrain.get(k); checked += 1
        if b is None or 100 * v < 100 * b - 3 - 1e-9:
            fails.append(f"{k}: {None if v is None else round(100 * v, 1)} % vs base {None if b is None else round(100 * b, 1)} %")
    return _res("C6_terrain", fails, checked)


def c7(failed_starts) -> dict:
    ok = failed_starts is not None and failed_starts == 0
    return {"criterion": "C7_start_gate", "pass": ok, "checked": int(failed_starts is not None), "fails": [] if ok else [f"failed starts {failed_starts}"],
            "n_fails": 0 if ok else 1}


def c8(rows, base_rows, loads) -> dict:
    cand, base = cells(rows, kind="command"), cells(base_rows, kind="command")
    fails, checked = [], 0
    for ld in loads:
        a, b = cand.get((ld, _key((0.15, 0, 0)))), base.get((ld, _key((0.15, 0, 0))))
        ca, cb = (cell_stats(a)["cot"] if a else None), (cell_stats(b)["cot"] if b else None)
        checked += 1
        if ca is None or cb is None or ca > 1.10 * cb:
            fails.append(f"{ld}: CoT {ca} vs base {cb}")
    return _res("C8_energy", fails, checked)


def c9(rows, loads) -> dict:
    by = cells(rows, kind="command")
    fails, checked = [], 0
    for ld in loads:
        rs = by.get((ld, _key((0.22, 0, 0))))
        sat = cell_stats(rs)["sat"] if rs else None
        checked += 1
        if sat is None or sat > 0.10:
            fails.append(f"{ld}: saturation {sat}")
    return _res("C9_actuators", fails, checked)


def score(cand, base, suite) -> dict:
    """cand / base: {"rows": [...], "terrain": {...}, "failed_starts": int}. -> {"pass", "criteria": [...]} (C1-C9; C10 is Gazebo)."""
    loads = list(suite["loads"])
    sc = suite["scenarios"]
    crit = c_targets(cand["rows"], loads) + [
        c4(cand["rows"], base["rows"], loads),
        c5(cand["rows"], sc["names"], [tuple(c) for c in sc["commands"]]),
        c6(cand.get("terrain", {}), base.get("terrain", {})),
        c7(cand.get("failed_starts")),
        c8(cand["rows"], base["rows"], loads),
        c9(cand["rows"], loads)]
    seeds = {r["seed"] for r in cand["rows"]} | {r["seed"] for r in base["rows"]}
    return {"pass": all(c["pass"] for c in crit), "criteria": crit, "seeds": [min(seeds), max(seeds)] if seeds else None}


def selection_error(rows, loads=("none", "arm_folded", "arm_80g")) -> float | None:
    """Rule 1 of the plan: mean |ratio - 1| over SELECTION_CMDS x loads on VALIDATION seeds (< 10000 only). A cell with a fall or
    no ratio counts as error 1.0 (never better than walking)."""
    if any(r["seed"] >= HELDOUT_FIRST_SEED for r in rows):
        raise ValueError("validation selection must never see held-out seeds (>= 10000)")
    by = cells(rows, kind="command")
    errs = []
    for ld in loads:
        for cmd in SELECTION_CMDS:
            rs = by.get((ld, _key(cmd)))
            s = cell_stats(rs) if rs else None
            errs.append(1.0 if s is None or s["falls"] or s["ratio"] is None else abs(s["ratio"] - 1))
    return sum(errs) / len(errs) if errs else None


def select(candidates: dict) -> str | None:
    """candidates: {name: {"step": int, "failed_starts": int, "rows": [...]}} -> the ONE name for the held-out suite: start gate 0
    failures, lowest selection_error, ties (equal to 6 decimals) -> the earlier step."""
    ok = [(selection_error(c["rows"]), c["step"], n) for n, c in candidates.items() if c.get("failed_starts") == 0]
    ok = [(round(e, 6) if e is not None else None, st, n) for e, st, n in ok]
    ok = [x for x in ok if x[0] is not None and not math.isnan(x[0])]
    return min(ok)[2] if ok else None
