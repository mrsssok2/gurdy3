"""VLA held-out grasp eval, pure part (docs/results/vla_eval.md; rule in docs/results/vla_plan.md). No ROS, no torch.

FIXED 2026-12-03 BEFORE any eval run (changes later only for bugs, recorded with the reason):

ONE scorer for BOTH controllers (window_outcome), on the object's ground-truth z / xy sampled through the whole grasp segment
(from the aligned pose to the end of the segment):
  rise      = z - z at rest
  success   = rise >= LIFT_OK (0.03 m) CONTINUOUSLY for >= HOLD_OK_S (5.0 s sim) at some point, and the fingers apart (not
              closed on nothing / wedged) at the middle of that window (gurdy_core.grasp_test.fingers_apart)
  dropped   = rose >= 0.03 m, no 5 s window, and the object back near the floor (rise <= 0.01 m) at some point after it rose
  slipped   = rose >= 0.03 m, no 5 s window, not back on the floor
  missed    = never rose 0.03 m
  knocked   = the object's xy moved > 0.03 m from its rest position before it first rose 0.005 m (flag, any outcome)
The pipeline also keeps its own grasp_test.classify outcome (info only).

VLA action execution (the demos' action = the LAST commanded arm target + gripper effort, gurdy_core.vla_export):
  every control tick (10 Hz sim) one action; the arm gets a NEW trajectory goal when the predicted target differs from the last
  sent goal by > GOAL_EPS (0.005 rad, any joint), with duration clamp(max |target - measured| / V_EXEC (0.5 rad/s), 0.3, 3.0) s;
  the gripper gets +3 N (open) if the predicted effort >= 0 else -3 N (close) (the demos used exactly +-3 N).
  The rollout ends after MAX_ROLLOUT_S (45 s sim; demos 23-32 s) or when the success window has been seen and 2 s more passed.
"""
from __future__ import annotations

import math

LIFT_OK = 0.03
HOLD_OK_S = 5.0
FLOOR_TOL = 0.01
KNOCK_TOL = 0.03
LIFTOFF = 0.005
GOAL_EPS = 0.005
V_EXEC = 0.5
DUR_MIN, DUR_MAX = 0.3, 3.0
GRIP_EFFORT = 3.0
MAX_ROLLOUT_S = 45.0
CONTROL_HZ = 10.0


def window_outcome(samples, z_rest: float, xy_rest, fingers_apart=None) -> dict:
    """samples: [(t_sim, z, x, y, fingers_or_None)] in time order. fingers_apart: callable(fingers) -> bool (None = not checked).
    -> {outcome, top_rise, best_window_s, knocked, detail}."""
    if not samples:
        return {"outcome": "error", "top_rise": None, "best_window_s": 0.0, "knocked": False, "detail": "no object pose samples"}
    knocked, lifted_any = False, False
    for t, z, x, y, _ in samples:
        if z - z_rest >= LIFTOFF:
            lifted_any = True
            break
        if xy_rest is not None and math.hypot(x - xy_rest[0], y - xy_rest[1]) > KNOCK_TOL:
            knocked = True
    top = max(z - z_rest for _, z, _, _, _ in samples)
    best, best_mid, start = 0.0, None, None
    for i, (t, z, *_r) in enumerate(samples):
        if z - z_rest >= LIFT_OK:
            if start is None:
                start = i
            dur = t - samples[start][0]
            if dur > best:
                best, best_mid = dur, (samples[start][0] + t) / 2
        else:
            start = None
    if top < LIFT_OK:
        return {"outcome": "missed", "top_rise": round(top, 4), "best_window_s": 0.0, "knocked": knocked,
                "detail": f"rose only {top * 100:.1f} cm" + ("" if lifted_any else " (never left the floor)")}
    if best >= HOLD_OK_S - 1e-9:
        if fingers_apart is not None:
            f_mid = min(((abs(t - best_mid), f) for t, _, _, _, f in samples if f is not None), default=(0, None),
                        key=lambda p: p[0])[1]
            if f_mid is not None and not fingers_apart(f_mid):
                return {"outcome": "missed", "top_rise": round(top, 4), "best_window_s": round(best, 2), "knocked": knocked,
                        "detail": "lifted with the fingers closed: not held between them (wedged)"}
        return {"outcome": "success", "top_rise": round(top, 4), "best_window_s": round(best, 2), "knocked": knocked, "detail": ""}
    t_up = next(t for t, z, *_r in samples if z - z_rest >= LIFT_OK)
    back = any(z - z_rest <= FLOOR_TOL for t, z, *_r in samples if t > t_up)
    return {"outcome": "dropped" if back else "slipped", "top_rise": round(top, 4), "best_window_s": round(best, 2),
            "knocked": knocked, "detail": f"held >= 3 cm for {best:.1f} s only" + ("; back on the floor" if back else "")}


def need_new_goal(last_goal, target) -> bool:
    return last_goal is None or max(abs(a - b) for a, b in zip(last_goal, target)) > GOAL_EPS


def goal_duration(q_now, target) -> float:
    d = max(abs(a - b) for a, b in zip(q_now, target))
    return min(DUR_MAX, max(DUR_MIN, d / V_EXEC))


def split_action(action) -> tuple[list, float]:
    """6 values -> (5 arm joint targets, gripper effort command +-GRIP_EFFORT)."""
    a = [float(v) for v in action]
    if len(a) != 6 or not all(math.isfinite(v) for v in a):
        raise ValueError(f"bad action {action!r}")
    return a[:5], (GRIP_EFFORT if a[5] >= 0 else -GRIP_EFFORT)


def summarize(rows) -> dict:
    """rows: per-try dicts with controller, run, outcome (window scorer), knocked -> per controller totals."""
    out = {}
    for r in rows:
        c = out.setdefault(r["controller"], {"tries": 0, "success": 0, "dropped": 0, "slipped": 0, "missed": 0, "error": 0,
                                              "knocked": 0, "runs": {}})
        c["tries"] += 1
        o = r.get("outcome", "error")
        c[o if o in ("success", "dropped", "slipped", "missed") else "error"] += 1
        c["knocked"] += bool(r.get("knocked"))
        rr = c["runs"].setdefault(str(r.get("run")), {"tries": 0, "success": 0})
        rr["tries"] += 1
        rr["success"] += o == "success"
    return out


def verdict(summ: dict, runtime_pass: bool | None, n_expected: int) -> dict:
    """vla_plan.md rules. 1: VLA success >= pipeline + 6 (of 60). 2: knocked + dropped <= the pipeline's (leg / floor contacts
    are NOT measured by the bench: reported as not measured). 3: no claims in the bench (checked in rule 5). 4: the inference
    check verdict. 5: end-to-end fetch: not run here. Missing data never passes."""
    p, v = summ.get("pipeline"), summ.get("vla")
    rules = {}
    complete = bool(p and v and p["tries"] == n_expected and v["tries"] == n_expected)
    rules["1_success"] = {"pass": complete and v["success"] >= p["success"] + 6,
                          "detail": f"VLA {v and v['success']} vs pipeline {p and p['success']} of {n_expected} (needs +6)"}
    dmg = lambda s: s["knocked"] + s["dropped"]                                 # noqa: E731
    rules["2_no_new_damage"] = {"pass": complete and dmg(v) <= dmg(p),
                                "detail": f"knocked + dropped: VLA {v and dmg(v)} vs pipeline {p and dmg(p)}; leg / floor contacts not measured"}
    rules["3_honesty"] = {"pass": None, "detail": "the grasp bench makes no claims; checked in the end-to-end fetch (rule 5)"}
    rules["4_runtime"] = {"pass": runtime_pass, "detail": "docs/results/vla_infer_check.md verdict"}
    rules["5_end_to_end"] = {"pass": None, "detail": "not run (needs the VLA inside the fetch pipeline)"}
    failed = [k for k, r in rules.items() if r["pass"] is False]
    decision = ("pipeline stays (rule " + ", ".join(failed) + " failed)" if failed
                else "not decided: rules not run / not measured: " + ", ".join(k for k, r in rules.items() if r["pass"] is None))
    return {"rules": rules, "complete": complete, "decision": decision}
