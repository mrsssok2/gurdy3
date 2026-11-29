"""VLN step 0 (2026-11-29, after overnight_1129_vln: paths ~2.2x the reference, SPL 0.45):
  * SPL from the RAW sampled GT path and from the FILTERED one (a pose counts after >= 0.25 m of movement), side by side;
  * pass-through of intermediate waypoints behind a default-off flag: no stop (cancel + zero + 2 s hold) at every door / room entry.
RosBackend + FakePort (lab4 walls) and MockBackend, no ROS."""
import json
import math

import pytest

from brain.tests.test_vln_ros import GO, LAB, R, S, backend, port
from brain.vln import metrics as M
from brain.vln.executor import PASS_THROUGH_M, VLNExecutor
from brain.vln.plan import validate
from brain.vln.world import VLNWorld


# ---------------------------------------------------------------- metrics: raw vs filtered path

def swaying_line(length=4.0, hz=3.0, speed=0.06, amp=0.03, stride_hz=1.0):
    """A straight 4 m walk sampled at ~3 Hz with a +-3 cm lateral body sway at the stride frequency (hexapod tripod gait)."""
    n = int(length / speed * hz)
    return [(k / hz, speed * k / hz, amp * math.sin(2 * math.pi * stride_hz * k / hz)) for k in range(n + 1)]


def test_filtered_path_ignores_body_sway_raw_counts_it():
    tr = swaying_line()
    raw, filt = M.path_length(tr), M.path_length_filtered(tr)
    assert raw > 1.5 * 4.0                                   # sway counted as distance
    assert filt == pytest.approx(4.0, abs=0.05)


def test_filtered_path_keeps_real_detours_and_the_last_stretch():
    tr = [(0, 0.0, 0.0), (1, 1.0, 0.0), (2, 1.0, 1.0), (3, 0.0, 1.0), (4, 0.0, 1.1)]       # a real U-turn + a 0.1 m tail
    assert M.path_length_filtered(tr) == pytest.approx(3.1)
    assert M.path_length_filtered([]) == 0.0 and M.path_length_filtered([(0, 1.0, 1.0)]) == 0.0


def test_episode_and_aggregate_report_both_spl():
    tr = swaying_line()
    goal = {"kind": "point", "x": 4.0, "y": 0.0, "radius": 0.5}
    w = type("W", (), {"room_of": staticmethod(lambda x, y: "room A")})()
    e = M.episode(tr, goal, w, 4.0)
    assert e["success"] and e["spl"] < 0.7 and e["spl_f"] == pytest.approx(1.0, abs=0.02)
    agg = M.aggregate([e])
    assert agg["spl"] == e["spl"] and agg["spl_f"] == e["spl_f"]


def test_gazebo_report_shows_raw_and_filtered_columns():
    from brain.vln import gazebo_eval as G
    s = {"id": "x", "kind": "nav", "success": True, "path_len": 18.4, "path_len_f": 12.3, "ref_len": 8.0, "spl": 0.44, "spl_f": 0.65,
         "wrong_room": False, "avoid_viol": False, "false_claims": 0, "reply": "ok", "oracle": True}
    md = G.report_md("t", [s], G.aggregate([s]))
    assert "SPL (raw GT path)" in md and "SPL (filtered path, 0.25 m steps)" in md and "18.4 / 12.3 / 8.0" in md and "0.44 / 0.65" in md


# ---------------------------------------------------------------- pass-through on RosBackend + FakePort

TEXT = "go to room D but avoid room B"
RAW = json.dumps(GO(S("enter", room="room D"), avoid=["room B"]))          # A -> door A-C -> door C-D -> room D: 3 waypoints


def walk(pass_through, fp=None):
    be, fp = backend(fp=fp)
    w = VLNWorld.from_backend(be)
    plan = validate(RAW, TEXT, w)
    assert plan.ok and len(plan.waypoints) == 3
    res = VLNExecutor(be, lambda: VLNWorld.from_backend(be), pass_through=pass_through).run(plan, RAW, TEXT)
    return res, be, fp, plan


def test_flag_off_stops_at_every_waypoint_as_before():
    res, be, fp, plan = walk(False)
    assert res.ok and res.reply == "I'm in room D (the kitchen)."
    assert [l["passed_through"] for l in res.legs] == [False, False, False]
    assert len(fp.zero_holds) >= 3                                          # cancel + zero + 2 s hold at the end of every leg


def test_pass_through_does_not_stop_at_intermediate_waypoints():
    off, _, fp_off, _ = walk(False)
    res, be, fp, plan = walk(True)
    assert res.ok and res.reply == off.reply and res.rooms_visited == off.rooms_visited == ["room A", "room C", "room D"]
    assert [l["passed_through"] for l in res.legs] == [True, True, False]   # the FINAL waypoint is a normal arrival
    assert len(fp.zero_holds) == len(fp_off.zero_holds) - 2                  # two stops fewer
    assert res.trajectory[-1][0] < off.trajectory[-1][0]                     # and it is faster
    for wp in plan.waypoints[:-1]:                                           # every intermediate waypoint still passed closely
        assert min(math.hypot(x - wp["x"], y - wp["y"]) for _, x, y in res.trajectory) <= PASS_THROUGH_M
    assert not any(2.0 < x < 6.0 and -2.0 < y < 2.0 for _, x, y in res.trajectory)          # avoid still enforced
    states = [g["state"] for g in fp.goals.values()]
    assert be._passed_h is None and states.count("running") == 0            # no Nav2 goal left behind


def test_passed_goal_is_cancelled_when_no_next_goal_follows():
    be, fp = backend()
    r = be.go_to(point={"x": -0.7, "y": 2.0})
    assert r.ok
    for _ in range(4):
        fp.advance(0.5)
        be.tick()
    h = be.task.cur["h"]
    assert be.pass_through() and be.task is None and be._passed_h == h
    assert fp.goals[h]["state"] == "running"                                  # still moving: no stop
    for _ in range(12):                                                       # nobody sends the next goal: grace 5 s
        fp.advance(0.5)
        be.tick()
    assert be._passed_h is None and h in fp.cancelled_goals


@pytest.mark.parametrize("how", ["stop", "estop"])
def test_stop_and_estop_cancel_a_passed_goal(how):
    be, fp = backend()
    be.go_to(point={"x": -0.7, "y": 2.0})
    fp.advance(1.0)
    be.tick()
    h = be.task.cur["h"]
    be.pass_through()
    be.stop() if how == "stop" else be.estop(True)
    assert be._passed_h is None and h in fp.cancelled_goals


def test_pass_through_only_ends_go_to_tasks():
    be, fp = backend()
    assert be.pass_through() is False                                         # nothing running
    be.turn("left", 90)
    assert be.pass_through() is False and be.task is not None


# ---------------------------------------------------------------- mock backend + wiring

def test_pass_through_on_the_mock_backend():
    from brain.mock import gazebo_lab4 as lab
    from brain.mock.backend import MockBackend
    be = MockBackend(lab())
    w = VLNWorld.from_backend(be)
    plan = validate(RAW, TEXT, w)
    res = VLNExecutor(be, lambda: VLNWorld.from_backend(be), pass_through=True).run(plan, RAW, TEXT)
    assert res.ok and res.reply == "I'm in room D (the kitchen)."
    assert [l["passed_through"] for l in res.legs][:-1] == [True] * (len(plan.waypoints) - 1)


def test_backend_without_pass_through_keeps_the_old_behaviour():
    class NoPT:
        pass
    ex = VLNExecutor(NoPT(), lambda: None, pass_through=True)
    assert ex.pass_through is False


def test_flag_reaches_the_executor_from_the_agent(monkeypatch):
    from brain.agent.graph import Agent
    from brain.agent.llm import KeywordLLM
    from brain.eval import vln_dev as D
    from brain.tools import ToolLayer
    from brain.vln import executor as E
    from brain.vln.planner import VLNPlanner
    seen = []
    orig = E.VLNExecutor.__init__

    def spy(self, *a, **kw):
        seen.append(kw.get("pass_through"))
        orig(self, *a, **kw)
    monkeypatch.setattr(E.VLNExecutor, "__init__", spy)
    be, fp = backend()
    vln = VLNPlanner(D.OracleLLM())
    assert vln.pass_through is False                                          # default off
    vln.pass_through = True
    Agent(ToolLayer(be), KeywordLLM(be.known_places), vln=vln).say("go to the red barrel")
    assert seen == [True]


def test_runner_and_script_flags():
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    assert "--pass-through" in (root / "brain/ros/vln_eval_runner.py").read_text()
    sh = (root / "scripts/vln_eval.sh").read_text()
    assert '[ "${PASS_THROUGH:-0}" = 1 ] && OLLAMA_ARG="--pass-through"' in sh and '"pass_through": ${PASS_THROUGH:-0}' in sh
