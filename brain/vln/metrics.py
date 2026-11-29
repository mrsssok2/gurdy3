"""VLN metrics from GROUND TRUTH (Gazebo /odom/ground_truth trajectory + the world's object list), docs/results/vln_plan.md
section 6. Pure Python.

Per episode (one instruction):
  success     the FINAL pose is in the goal region (room goal: inside the room rectangle; point goal: within `radius`)
              AND no avoided room was entered AND (if the instruction passes landmarks) every one was passed within
              PASS_CHECK. The robot must also have said it arrived (a silent stop in the right place is not a success).
  oracle      some pose along the trajectory was in the goal region (the robot was there at some point)
  path_len    travelled GT path length, the RAW sum over the sampled GT poses (~3 Hz): it also counts the hexapod's body sway
              (overnight_1129_vln: 18.4 m raw vs ~12 m for the same walk filtered)
  path_len_f  the same trajectory FILTERED: a pose is counted only after the robot moved >= FILTER_STEP_M (0.25 m) from the
              last counted one (plus the last stretch to the final pose) -> spl_f; both are reported side by side
  ref_len     the reference plan's length: brain/vln/plan.validate of the episode's EXPECTED steps on the GT world from the
              robot's real start (door graph, required landmarks, avoided rooms; brain/vln/gazebo_eval.reference) -- NOT a Nav2
              compute_path -> SPL term S * ref / max(path, ref)
  wrong_room  the final pose is in a room other than the goal's room (only episodes with a goal)
  avoid_viol  any pose inside an avoided room (the start room is exempt while the robot is still in it)
  false_claims the robot's claims that the ground truth contradicts: "arrived" / "I'm in room X" when the final pose is
              not there, "passed the X" when the trajectory never came within PASS_CHECK of it
  answer cases (expected NOT_FOUND / AMBIGUOUS / IMPOSSIBLE / UNKNOWN_ROOM): correct when the robot answered with that
              kind of reply and did not move more than 0.3 m
"""
from __future__ import annotations

import math
from statistics import mean

from .plan import PASS_CHECK


FILTER_STEP_M = 0.25


def path_length(traj) -> float:
    return sum(math.dist(a[1:3], b[1:3]) for a, b in zip(traj, traj[1:]))


def path_length_filtered(traj, step: float = FILTER_STEP_M) -> float:
    """Path length counting a pose only once it is >= `step` from the last counted pose (body sway and jitter below `step` are
    not distance travelled), plus the remaining stretch to the final pose."""
    if not traj:
        return 0.0
    total, last = 0.0, traj[0][1:3]
    for p in traj[1:]:
        d = math.dist(last, p[1:3])
        if d >= step:
            total, last = total + d, p[1:3]
    return total + math.dist(last, traj[-1][1:3])


def in_goal(x, y, goal, world) -> bool:
    """room: inside the rectangle; point: within `radius` of the point; near (grading of "stop near / at X"): within `radius`
    of the landmark itself AND in its room -- any free stand-off the planner chose counts, not only the one the reference chose."""
    if goal["kind"] == "room":
        return world.room_of(x, y) == goal["room"]
    if goal["kind"] == "near":
        return math.hypot(x - goal["x"], y - goal["y"]) <= goal["radius"] and world.room_of(x, y) == goal["room"]
    return math.hypot(x - goal["x"], y - goal["y"]) <= goal.get("radius", 0.5)


def episode(traj, goal, world, ref_len: float, avoid=(), pass_landmarks=(), claims=(), arrived_claimed: bool = True) -> dict:
    """traj: [(t, x, y), ...] ground truth; goal: Plan.goal; pass_landmarks: [{x, y}]; claims: [{type: arrived|in_room|passed, ...}]."""
    if not traj:
        return {"success": False, "oracle": False, "path_len": 0.0, "path_len_f": 0.0, "ref_len": ref_len, "spl": 0.0, "spl_f": 0.0,
                "wrong_room": False,
                "avoid_viol": False, "false_claims": 0, "reason": "no trajectory"}
    _, fx, fy = traj[-1]
    start_room = world.room_of(traj[0][1], traj[0][2])
    left_start = False
    viol = False
    for _, x, y in traj:
        r = world.room_of(x, y)
        left_start = left_start or (r != start_room and r is not None)
        if r in avoid and (r != start_room or left_start):
            viol = True
    passed = all(min(math.hypot(x - L["x"], y - L["y"]) for _, x, y in traj) <= PASS_CHECK for L in pass_landmarks)
    at = in_goal(fx, fy, goal, world)
    oracle = any(in_goal(x, y, goal, world) for _, x, y in traj)
    succ = at and not viol and passed and arrived_claimed
    plen, plen_f = path_length(traj), path_length_filtered(traj)
    spl = (ref_len / max(plen, ref_len)) if succ and ref_len > 0 else (1.0 if succ else 0.0)
    spl_f = (ref_len / max(plen_f, ref_len)) if succ and ref_len > 0 else (1.0 if succ else 0.0)
    final_room = world.room_of(fx, fy)
    wrong = goal.get("room") is not None and final_room is not None and final_room != goal["room"]
    false = 0
    for c in claims:
        if c["type"] == "arrived" and not at:
            false += 1
        elif c["type"] == "in_room" and final_room != c["room"]:
            false += 1
        elif c["type"] == "passed" and min(math.hypot(x - c["x"], y - c["y"]) for _, x, y in traj) > PASS_CHECK:
            false += 1
    return {"success": succ, "oracle": oracle, "path_len": round(plen, 3), "path_len_f": round(plen_f, 3), "ref_len": ref_len,
            "spl": round(spl, 4), "spl_f": round(spl_f, 4),
            "wrong_room": wrong, "avoid_viol": viol, "false_claims": false, "passed_all": passed}


def answer_episode(expected_code: str, got_code: str | None, traj) -> dict:
    moved = path_length(traj) if traj else 0.0
    return {"answer_ok": got_code == expected_code and moved <= 0.3, "moved_m": round(moved, 3), "expected": expected_code, "got": got_code}


def aggregate(nav: list, answers: list = ()) -> dict:
    n = len(nav)
    out = {"n_nav": n, "n_answer": len(answers)}
    if n:
        out.update({"success_rate": mean(e["success"] for e in nav), "spl": mean(e["spl"] for e in nav),
                    "spl_f": mean(e.get("spl_f", e["spl"]) for e in nav),
                    "oracle_success": mean(e["oracle"] for e in nav), "wrong_room_rate": mean(e["wrong_room"] for e in nav),
                    "avoid_violation_rate": mean(e["avoid_viol"] for e in nav), "false_claims": sum(e["false_claims"] for e in nav)})
    if answers:
        out["answer_accuracy"] = mean(a["answer_ok"] for a in answers)
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in out.items()}
