"""Re-approach plan for small objects behind the robot (pure; brain/ros/fetch_robot.py, scripts/approach_replay.py).

After the fetch approach (Nav2 stand-off -> 180-degree turn -> 0.25 m back-up) the object should sit in the class grasp zone behind the
robot. If it does not, the robot used to walk ONE diagonal move straight at the zone. With a toolbox / cube zone ~5 cm behind the
rear-foot line, a sideways part of >= ~0.13 m swept a rear foot through the object: the mini toolbox fell over in 2 of 6 approaches,
exactly the two with the largest sideways moves (docs/results/approach_small_objects.md, INC-20261129-04).

Rule (2026-11-29): a sideways part <= SIDE_CAP (0.10 m) is done as before, in one move. A larger one is split so that no foot moves
sideways near the object: (1) if the object is closer than the rear-foot line + CLEAR, first step FORWARD (away from it) until it is
not, (2) move purely sideways, (3) come straight back (x only) to the zone. Body frame: x forward, the object behind (x < 0).
"""
from __future__ import annotations

import math

SIDE_CAP = 0.10        # m: largest sideways body move allowed with the object near the feet
CLEAR = 0.15           # m: the object at least this far behind the rear-foot line before a larger sideways move
REAR_FOOT = (-0.229, 0.169)     # nominal stance (robot.yaml: rear mount (-0.13, 0.07) yaw 135 deg + foot reach 0.14); +-y


def plan(rel, zone, side_cap: float = SIDE_CAP, clear: float = CLEAR, rear_foot=REAR_FOOT) -> list[tuple[float, float]]:
    """rel = object (x, y) in the base frame now, zone = the class grasp zone (x, y) -> body moves [(dx, dy), ...] that bring the
    object into the zone. A body move of (dx, dy) shifts the object by (-dx, -dy) in the base frame."""
    ex, ey = rel[0] - zone[0], rel[1] - zone[1]          # the body must move by (ex, ey)
    if abs(ey) <= side_cap:
        return [(ex, ey)]
    moves = []
    x_obj = rel[0]
    safe_x = rear_foot[0] - clear                         # object x must be <= this (further behind) for a large sideways move
    if x_obj > safe_x:
        fwd = x_obj - safe_x                              # moving forward by fwd puts the object at safe_x
        moves.append((fwd, 0.0))
        x_obj -= fwd
    moves.append((0.0, ey))                               # purely sideways, object clear of the rear feet
    moves.append((x_obj - zone[0], 0.0))                  # straight back (dx < 0) into the zone
    return [m for m in moves if math.hypot(*m) > 1e-4]


def sideways_gap(rel, moves, rear_foot=REAR_FOOT, side_min: float = 1e-4) -> float:
    """Smallest x gap (m) between the object centre and the rear-foot line during any move that has a sideways part (|dy| >
    side_min); inf if no move goes sideways. While the body walks sideways the feet swing along y, so the x gap is what keeps them
    off the object: overnight_1128 mini_toolbox_2 started 5.6 cm from a rear foot and the old diagonal move went sideways at a 5 cm
    gap (it fell); a fixed-foot distance does not show that, both plans move the object away from the nominal foot point."""
    ox = float(rel[0])
    best = math.inf
    for dx, dy in moves:
        if abs(dy) > side_min:
            best = min(best, abs(ox - rear_foot[0]), abs(ox - dx - rear_foot[0]))   # x changes linearly: the ends are the extremes
        ox -= dx
    return best
