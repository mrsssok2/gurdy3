"""Pure scoring of speed_v1 (rl/speed_v1_score.py): readings fixed before any faster-gait training. No MuJoCo needed."""
import os
import sys

import pytest
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import speed_v1_score as S  # noqa: E402

SUITE = yaml.safe_load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "heldout", "speed_v1.yaml")))
LOADS = list(SUITE["loads"])


def row(cmd, ratio=1.0, load="none", seed=10000, fell=False, kind="command", cot=7.0, sat=0.0, **kw):
    i = S.main_axis(cmd)
    vel = None if fell else [0.0, 0.0, 0.0]
    if vel is not None:
        vel[i] = cmd[i] * ratio
    return {"kind": kind, "load": load, "cmd": list(cmd), "seed": seed, "fell": fell, "vel": vel, "cot": cot, "sat_frac": sat, **kw}


def all_commands():
    c = SUITE["commands"]
    return [tuple(x) for k in ("forward", "lateral", "turn", "mixed") for x in c[k]]


def full(ratio=1.0, seeds=(10000, 10001), cot=7.0, sat=0.02, scen_ratio=0.95):
    rows = [row(c, ratio, ld, s, cot=cot, sat=sat) for ld in LOADS for c in all_commands() for s in seeds]
    rows += [row(tuple(c), scen_ratio, ld, s, kind="scenario", scenario=sc) for sc in SUITE["scenarios"]["names"]
             for c in SUITE["scenarios"]["commands"] for ld in ("none", "arm_80g") for s in seeds]
    terrain = {(ld, t, lv): 0.95 for ld in ("none", "arm_folded") for t, lvs in SUITE["terrain"]["cells"].items() for lv in lvs}
    return {"rows": rows, "terrain": terrain, "failed_starts": 0}


def test_main_axis_for_every_suite_cell():
    c = SUITE["commands"]
    assert all(S.main_axis(x) == 0 for x in c["forward"] + c["mixed"])
    assert all(S.main_axis(x) == 1 for x in c["lateral"]) and all(S.main_axis(x) == 2 for x in c["turn"])


def test_identical_policy_passes_against_itself():
    v = S.score(full(), full(), SUITE)
    assert v["pass"], [c for c in v["criteria"] if not c["pass"]]
    assert [c["criterion"] for c in v["criteria"]] == ["C1_forward_target", "C2_lateral_target", "C3_turn_target", "C4_no_regression",
                                                       "C5_robust", "C6_terrain", "C7_start_gate", "C8_energy", "C9_actuators"]


@pytest.mark.parametrize("change,crit", [
    (lambda c: c["rows"].__setitem__(0, {**c["rows"][0], "fell": True, "vel": None}), None),
    (lambda c: c.__setitem__("failed_starts", 1), "C7_start_gate"),
    (lambda c: c.__setitem__("failed_starts", None), "C7_start_gate"),
    (lambda c: c["terrain"].__setitem__(("none", "slopes", 12.0), 0.91), "C6_terrain"),
])
def test_single_defects_fail(change, crit):
    cand = full()
    change(cand)
    v = S.score(cand, full(), SUITE)
    assert not v["pass"]
    if crit:
        assert [c["criterion"] for c in v["criteria"] if not c["pass"]] == [crit]


def test_target_band_and_falls():
    base = full()
    cand = full()
    for r in cand["rows"]:
        if r["kind"] == "command" and tuple(r["cmd"]) == (0.22, 0, 0) and r["load"] == "arm_80g":
            r["vel"][0] = 0.22 * 0.89
    bad = {c["criterion"] for c in S.score(cand, base, SUITE)["criteria"] if not c["pass"]}
    assert "C1_forward_target" in bad


def test_c4_uses_the_baseline_error_plus_002():
    base = full(ratio=0.95)                    # baseline 5 % off
    assert S.c4(full(ratio=0.931)["rows"], base["rows"], LOADS)["pass"]          # 6.9 % <= 7 %
    assert not S.c4(full(ratio=0.92)["rows"], base["rows"], LOADS)["pass"]       # 8 % > 7 %
    assert S.in_c4((0.15, 0.08, 0.3)) and not S.in_c4((0.22, 0, 0.3)) and not S.in_c4((0, 0.13, 0))


def test_c5_one_fall_allowed_two_not():
    rows = full(scen_ratio=0.9)["rows"]
    sc, cmd = SUITE["scenarios"]["names"][0], tuple(SUITE["scenarios"]["commands"][0])
    one = [r for r in rows if r["kind"] == "scenario" and r["scenario"] == sc and tuple(r["cmd"]) == cmd and r["load"] == "none"]
    one[0].update(fell=True, vel=None)
    assert S.c5(rows, SUITE["scenarios"]["names"], [tuple(c) for c in SUITE["scenarios"]["commands"]])["pass"]
    one[1].update(fell=True, vel=None)
    assert not S.c5(rows, SUITE["scenarios"]["names"], [tuple(c) for c in SUITE["scenarios"]["commands"]])["pass"]


def test_c8_c9_every_load():
    base = full(cot=7.0)
    assert S.c8(full(cot=7.7)["rows"], base["rows"], LOADS)["pass"]
    assert not S.c8(full(cot=7.71)["rows"], base["rows"], LOADS)["pass"]
    assert S.c9(full(sat=0.10)["rows"], LOADS)["pass"] and not S.c9(full(sat=0.11)["rows"], LOADS)["pass"]


def test_missing_data_never_passes():
    v = S.score({"rows": [], "terrain": {}, "failed_starts": None}, full(), SUITE)
    assert not v["pass"] and not any(c["pass"] for c in v["criteria"])


def test_selection_refuses_heldout_seeds_and_picks_lowest_then_earliest():
    val = lambda r: full(ratio=r, seeds=(0, 1))["rows"]  # noqa: E731
    with pytest.raises(ValueError):
        S.selection_error(full()["rows"])
    cands = {"ck5": {"step": 5_000_000, "failed_starts": 0, "rows": val(0.90)},
             "ck10": {"step": 10_000_000, "failed_starts": 0, "rows": val(0.97)},
             "ck15": {"step": 15_000_000, "failed_starts": 0, "rows": val(1.03)},
             "ck20": {"step": 20_000_000, "failed_starts": 2, "rows": val(1.0)}}
    assert S.select(cands) == "ck10"                     # |0.97-1| == |1.03-1| -> earlier; ck20 fails the start gate
    rows = val(1.0)
    for r in rows:
        if tuple(r["cmd"]) == (0.0, 0.13, 0.0) and r["load"] == "arm_80g":
            r.update(fell=True, vel=None)
    assert S.selection_error(rows) == pytest.approx(1.0 / 9)
    assert S.select({"x": {"step": 1, "failed_starts": 1, "rows": val(1.0)}}) is None
