"""speed_v1 runner (rl/tools/speed_v1.py): seed splits, loads, start gate at the new limits, job plan; scoring guards. rl image."""
import json
import os
import sys

import pytest

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, HERE)
from tools import speed_v1 as R  # noqa: E402

SU = R.suite()


def test_seed_splits_never_mix():
    assert R.seeds_for("heldout", SU) == list(range(10000, 10020))
    v = R.seeds_for("validation", SU, 100)
    assert v == list(range(100)) and max(v) < 10000
    for bad in (0, 101):
        with pytest.raises(ValueError):
            R.seeds_for("validation", SU, bad)


def test_loads_are_welded_arm_configs():
    assert R.load_cfg("none", SU) is None
    assert R.load_cfg("arm_folded", SU) == {"pose": "folded", "payload_kg": 0.0}
    assert R.load_cfg("arm_80g", SU) == {"pose": "folded", "payload_kg": 0.08}


def test_start_gate_at_new_limits():
    import eval as E
    st = R.new_start_cmds()
    assert set(st) == set(E.START_CMDS) and len(st) * len(E.START_DELAYS) == 144
    assert st["+vx"][0] == pytest.approx((0.10 * 0.25 / 0.15, 0, 0), abs=1e-4)
    assert st["-wz"][0] == pytest.approx((0, 0, -0.45))
    assert st["s+vx"][0] == E.START_CMDS["s+vx"][0] and st["w+vy"] == E.START_CMDS["w+vy"]


def test_job_plan_counts():
    j = R.plan_jobs(SU, "p", {"env": {}}, "heldout", R.seeds_for("heldout", SU), ["command", "scenario", "terrain", "start"])
    ncmd = sum(len(SU["commands"][k]) for k in ("forward", "lateral", "turn", "mixed"))
    assert len(j["command"]) == 3 * ncmd * 20
    assert len(j["scenario"]) == len(SU["scenarios"]["names"]) * len(SU["scenarios"]["commands"]) * 2 * 20
    assert len(j["terrain"]) == 2 * sum(len(v) for v in SU["terrain"]["cells"].values()) and len(j["start"]) == 18


def test_score_and_select_refuse_the_wrong_split(tmp_path):
    val = {"policy": "r:5", "split": "validation", "seeds": [0, 1], "rows": [], "failed_starts": 0}
    held = {**val, "split": "heldout", "seeds": [10000, 10019]}
    (tmp_path / "v.json").write_text(json.dumps(val)); (tmp_path / "h.json").write_text(json.dumps(held))
    with pytest.raises(SystemExit):
        R.main(["score", "--cand", str(tmp_path / "v.json"), "--base", str(tmp_path / "h.json")])
    with pytest.raises(SystemExit):
        R.main(["select", str(tmp_path / "h.json")])


def test_eval_cfg_strips_training_only_keys():
    from tools.speed_v1 import eval_cfg
    cfg = {"env": {"obs_mode": "asym", "load_inputs": True, "arm_dr": {"p_arm": 0.6}, "command_curriculum": {"start": 0.6},
                   "command_limits": [0.25, 0.15, 0.9], "arm_load": {"payload_body": True}}, "reward": {}}
    e = eval_cfg(cfg, {"pose": "folded", "payload_kg": 0.08})["env"]
    assert e["load_inputs"] is True and e["arm_load"] == {"pose": "folded", "payload_kg": 0.08}
    assert not {"arm_dr", "command_curriculum", "command_limits"} & set(e) and "arm_dr" in cfg["env"]


def test_selection_only_cells():
    su = R.suite()
    full = R.plan_jobs(su, "p", {"env": {}}, "validation", [0, 1], ["command"])["command"]
    sel = R.plan_jobs(su, "p", {"env": {}}, "validation", [0, 1], ["command"], selection_only=True)["command"]
    keys = {R.S._key(j[5]) for j in sel}
    assert keys == {R.S._key(c) for c in R.S.SELECTION_CMDS} and len(sel) == 3 * len(su["loads"]) * 2 < len(full)
