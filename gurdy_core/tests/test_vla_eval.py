"""gurdy_core.vla_eval: the ONE held-out scorer (both controllers), the VLA action execution rule, summary + verdict."""
import pytest

from gurdy_core import vla_eval as VE


def trace(rises, dt=0.05, z0=0.02, xy=(0.0, 0.0), fingers=(0.02, 0.02)):
    return [(round(i * dt, 3), z0 + r, xy[0], xy[1], fingers) for i, r in enumerate(rises)]


def test_window_outcomes():
    up = [0.0] * 20 + [0.04] * int(5.5 / 0.05) + [0.0] * 20
    assert VE.window_outcome(trace(up), 0.02, (0, 0))["outcome"] == "success"
    short = [0.0] * 20 + [0.04] * int(3.0 / 0.05) + [0.0] * 20
    w = VE.window_outcome(trace(short), 0.02, (0, 0))
    assert w["outcome"] == "dropped" and 2.9 <= w["best_window_s"] <= 3.0
    stuck = [0.0] * 20 + [0.04] * int(3.0 / 0.05) + [0.02] * 20
    assert VE.window_outcome(trace(stuck), 0.02, (0, 0))["outcome"] == "slipped"
    assert VE.window_outcome(trace([0.0, 0.01, 0.02]), 0.02, (0, 0))["outcome"] == "missed"
    assert VE.window_outcome([], 0.02, (0, 0))["outcome"] == "error"


def test_knocked_only_before_liftoff_and_wedged():
    s = [(0.0, 0.02, 0.0, 0.0, None), (0.1, 0.02, 0.05, 0.0, None)] + trace([0.04] * 120, xy=(0.05, 0))
    assert VE.window_outcome(s, 0.02, (0, 0))["knocked"] is True
    s2 = trace([0.04] * 120, xy=(0.10, 0))                         # moved only while lifted: not knocked
    assert VE.window_outcome(s2, 0.02, (0, 0))["knocked"] is False
    w = VE.window_outcome(trace([0.04] * 120, fingers=(0.0, 0.0)), 0.02, (0, 0), fingers_apart=lambda f: sum(f) > 0.01)
    assert w["outcome"] == "missed" and "wedged" in w["detail"]


def test_execution_rule():
    assert VE.need_new_goal(None, [0] * 5) and not VE.need_new_goal([0] * 5, [0.004] * 5) and VE.need_new_goal([0] * 5, [0, 0, 0.01, 0, 0])
    assert VE.goal_duration([0] * 5, [0.01] * 5) == VE.DUR_MIN and VE.goal_duration([0] * 5, [5.0] * 5) == VE.DUR_MAX
    assert VE.goal_duration([0] * 5, [0.5, 0, 0, 0, 0]) == pytest.approx(1.0)
    assert VE.split_action([1, 2, 3, 4, 5, -0.2]) == ([1, 2, 3, 4, 5], -3.0) and VE.split_action([0] * 6)[1] == 3.0
    with pytest.raises(ValueError):
        VE.split_action([0] * 5)
    with pytest.raises(ValueError):
        VE.split_action([0, 0, 0, 0, 0, float("nan")])


def rows(ctrl, succ, n=60, dropped=0, knocked=0):
    out = []
    for i in range(n):
        o = "success" if i < succ else ("dropped" if i < succ + dropped else "missed")
        out.append({"controller": ctrl, "run": 1 + i % 2, "outcome": o, "knocked": i >= n - knocked})
    return out


def test_verdict_rules():
    s = VE.summarize(rows("pipeline", 40) + rows("vla", 46))
    v = VE.verdict(s, True, 60)
    assert v["rules"]["1_success"]["pass"] and v["rules"]["2_no_new_damage"]["pass"] and "not decided" in v["decision"]
    v = VE.verdict(VE.summarize(rows("pipeline", 40) + rows("vla", 45)), True, 60)
    assert v["rules"]["1_success"]["pass"] is False and v["decision"].startswith("pipeline stays")
    v = VE.verdict(VE.summarize(rows("pipeline", 40) + rows("vla", 50, dropped=1)), True, 60)
    assert v["rules"]["2_no_new_damage"]["pass"] is False
    v = VE.verdict(VE.summarize(rows("pipeline", 40) + rows("vla", 50, n=59)), True, 60)    # missing try never passes
    assert v["rules"]["1_success"]["pass"] is False and not v["complete"]
    assert VE.verdict(s, False, 60)["decision"].startswith("pipeline stays")
