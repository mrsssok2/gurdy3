"""gurdy_core/re_approach.py: no sideways body move > 0.10 m with a small object near the rear feet (INC-20261129-04)."""
import math

from gurdy_core import re_approach as RA

ZONE_TB = (-0.28, 0.0)        # mini toolbox / cube grasp zone (visual_servo.CLASS_INFO)


def end(rel, moves):
    x, y = rel
    for dx, dy in moves:
        x, y = x - dx, y - dy
    return x, y


def test_small_sideways_part_is_one_move_as_before():
    rel = (-0.38, 0.09)
    assert RA.plan(rel, ZONE_TB) == [(rel[0] - ZONE_TB[0], 0.09)]


def test_retest_mini_toolbox_3_is_split_and_ends_in_the_zone():
    rel = (-0.406, -0.192)                                # retest_1129 mini_toolbox_3 (fell over with the old diagonal move)
    m = RA.plan(rel, ZONE_TB)
    assert all(abs(dy) <= 1e-9 or abs(dx) <= 1e-9 for dx, dy in m)          # no diagonal move
    assert max(abs(dy) for _, dy in m) > RA.SIDE_CAP                          # the sideways move happens ...
    side_at = rel[0] - sum(dx for dx, _ in m[:[i for i, (_, dy) in enumerate(m) if dy][0]])
    assert side_at <= RA.REAR_FOOT[0] - RA.CLEAR + 1e-9                       # ... only with the object clear of the feet
    assert math.dist(end(rel, m), ZONE_TB) < 1e-9


def test_object_already_at_the_foot_line_steps_away_first():
    rel = (-0.28, 0.146)                                  # overnight_1128 mini_toolbox_2 (fell over)
    m = RA.plan(rel, ZONE_TB)
    assert m[0][0] > 0 and m[0][1] == 0                   # forward = away from the object
    assert math.dist(end(rel, m), ZONE_TB) < 1e-9


def test_sideways_moves_only_far_behind_the_rear_feet():
    for rel in ((-0.406, -0.192), (-0.28, 0.146)):               # the two toolbox falls
        old = RA.sideways_gap(rel, [(rel[0] - ZONE_TB[0], rel[1] - ZONE_TB[1])])
        new = RA.sideways_gap(rel, RA.plan(rel, ZONE_TB))
        assert old < 0.06 and new >= RA.CLEAR - 1e-9, (rel, old, new)


def test_sideways_gap_ignores_pure_x_moves():
    assert RA.sideways_gap((-0.40, 0.0), [(-0.12, 0.0)]) == float("inf")
