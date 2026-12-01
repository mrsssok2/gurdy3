"""Fixes after blind VLN v2 (docs/results/vln_blind_v2_rootcause.md, INC-20261201-06..09). Every fix is behind a default-OFF
flag: each section checks the old behaviour with the flag off and the fixed one with it on. Texts here are NOT copied from the
spent suite (regression set brain/eval/vln_regression_v2.yaml is used only through the gold-plan check)."""
import json

import pytest

from brain.agent.graph import Agent
from brain.agent.llm import KeywordLLM
from brain.mock import MockBackend, gazebo_lab4
from brain.tools import ToolLayer
from brain.vln import keyword
from brain.vln.plan import validate
from brain.vln.planner import VLNPlanner, might_be_nav


def _vworld():
    from brain.vln.gazebo_eval import gt_world, load_suite
    return gt_world(load_suite("brain/eval/vln_episodes_dev.yaml"))


def _agent(planner):
    be = MockBackend(gazebo_lab4("lab4_vln"))
    be.x, be.y, be.yaw = 0.0, 0.0, 0.0
    for o in be.world.objects:
        be._sight(o)
    return Agent(ToolLayer(be), KeywordLLM(be.known_places), vln=planner), be


class FakeLLM:
    def __init__(self, answer):
        self.answer = answer

    def __call__(self, system, user):
        return json.dumps(self.answer)


def _obj(cls, color=None):
    o = {"class": cls}
    if color:
        o["color"] = color
    return {"object": o}


# ------------------------------------------------------------------ fix 7: goal role (INC-20261201-06, the false claim)
from brain.vln.goalrole import stated_goal  # noqa: E402

SWAPPED_TEXT = "head to the yellow box, passing the mannequin"
SWAPPED = {"kind": "go", "steps": [{"action": "pass", "target": _obj("box", "yellow")},
                                   {"action": "pass", "target": _obj("mannequin")}], "avoid": []}      # both 'pass': goal last = the via
RIGHT = {"kind": "go", "steps": [{"action": "pass", "target": _obj("mannequin")},
                                 {"action": "stop", "target": _obj("box", "yellow")}], "avoid": []}


@pytest.mark.parametrize("text,goal", [
    (SWAPPED_TEXT, {"object": {"class": "box", "color": "yellow"}}),
    ("walk past the chair on your way to room B", {"room": "room B"}),
    ("go to the kitchen via the hallway", {"room": "room D"}),
    ("go to the office, go past the chair, then stop near the blue barrel", {"object": {"class": "barrel", "color": "blue"}}),
    ("make your way to the toolbox", {"object": {"class": "toolbox"}}),
    ("take me into room C through room A", {"room": "room C"}),
])
def test_stated_goal(text, goal):
    assert stated_goal(text, _vworld()) == goal


@pytest.mark.parametrize("text", ["go past the chair", "avoid room B", "turn around", "past the box to room B",
                                  "go to room B, then room D"])
def test_no_stated_goal_means_no_check(text):
    assert stated_goal(text, _vworld()) is None


def test_repair_turns_the_via_into_the_goal_flag_off():
    p = validate(json.dumps(SWAPPED), SWAPPED_TEXT, _vworld(), repair_final_pass=True)
    assert p.ok and p.repaired and p.waypoints[-1]["landmark"]["class"] == "mannequin"     # the blind v2 false claim, as before


def test_goal_role_rejects_the_swapped_plan():
    p = validate(json.dumps(SWAPPED), SWAPPED_TEXT, _vworld(), repair_final_pass=True, goal_role=True)
    assert not p.ok and not p.answered                      # a rejection: the fallback runs, nothing is walked
    q = validate(json.dumps(RIGHT), SWAPPED_TEXT, _vworld(), goal_role=True)
    assert q.ok and q.waypoints[-1]["landmark"]["class"] == "box"


def test_goal_role_planner_falls_back():
    off = VLNPlanner(FakeLLM(SWAPPED))
    off.repair_final_pass = True
    assert off.plan(SWAPPED_TEXT, _vworld()).source == "llm"
    on = VLNPlanner(FakeLLM(SWAPPED))
    on.repair_final_pass = on.goal_role = on.passing_after_goal = True
    p = on.plan(SWAPPED_TEXT, _vworld())
    assert p.ok and p.source == "keyword" and p.waypoints[-1]["landmark"]["class"] == "box"
    assert on.rejected == 1 and on.model_errors[-1]["error"] == "GOAL_ROLE"


@pytest.mark.parametrize("suite", ["brain/eval/vln_episodes_dev.yaml", "brain/eval/vln_regression_v1.yaml",
                                   "brain/eval/vln_regression_v2.yaml"])
def test_goal_role_never_rejects_a_gold_plan(suite):
    """Every expected plan in the committed VLN suites that validates ok without the check still does with it."""
    from brain.vln.gazebo_eval import gt_world, load_suite
    s = load_suite(suite)
    w = gt_world(s)
    n = 0
    for ep in s["episodes"]:
        exp = ep.get("expect", {})
        if exp.get("kind") != "go":
            continue
        if validate(json.dumps(exp), ep["text"], w).ok:
            n += 1
            assert validate(json.dumps(exp), ep["text"], w, goal_role=True).ok, ep["id"]
    assert n >= 2


def test_goal_role_on_dev46_gold():
    from brain.eval import vln_dev
    w, n = vln_dev.world(), 0
    for cid, text, ref, _exp in vln_dev.DEV:
        if isinstance(ref, dict) and ref.get("kind") == "go" and validate(json.dumps(ref), text, w).ok:
            n += 1
            assert validate(json.dumps(ref), text, w, goal_role=True).ok, cid
    assert n >= 30


# ------------------------------------------------------------------ fix 8: door hysteresis in the room-order check (INC-20261201-07)
from brain.vln.executor import order_step  # noqa: E402

DOORS = [(-0.7, 2.0), (2.0, 4.2)]
ROOMS = ["room A", "room C", "room D"]


def test_back_into_previous_room_at_a_door():
    # robot settled on the A side of door A-C (y = 2.00 is room A on the map) after it had entered C
    assert order_step(ROOMS, 1, "room A", (-0.70, 2.00), DOORS, hysteresis=False) == (1, "WRONG")
    assert order_step(ROOMS, 1, "room A", (-0.70, 2.00), DOORS, hysteresis=True) == (0, None)
    assert order_step(ROOMS, 0, "room C", (-0.72, 2.05), DOORS, hysteresis=True) == (1, None)      # and forward again


def test_hysteresis_only_near_a_door_and_only_the_previous_room():
    assert order_step(ROOMS, 1, "room A", (-1.5, 0.5), DOORS, hysteresis=True) == (1, "WRONG")     # far from any door
    assert order_step(ROOMS, 2, "room A", (2.0, 4.2), DOORS, hysteresis=True) == (2, "WRONG")      # not the previous room
    assert order_step(["room A", "room B"], 1, "room D", (2.0, 2.0), [(2.0, 2.0)], hysteresis=True) == (1, "WRONG")


def test_replay_of_a_door_wobble():
    """The order of rooms the robot's own pose crossed in the blind v2 wobble (A, C, A at the door, C, D, C at the next door):
    flag off -> WRONG at the first wobble; on -> no WRONG."""
    seq = [("room A", (0, 0)), ("room C", (-0.68, 2.04)), ("room A", (-0.70, 2.00)), ("room C", (-0.72, 2.05)),
           ("room D", (2.09, 4.19)), ("room C", (1.99, 4.15)), ("room D", (2.10, 4.30))]
    for hyst, want in ((False, "WRONG"), (True, None)):
        p, bad = 0, None
        for room, pose in seq:
            if room != ROOMS[p]:
                p, bad = order_step(ROOMS, p, room, pose, DOORS, hysteresis=hyst)
                if bad:
                    break
        assert bad == want
    assert p == 2


def test_executor_flag_plumbed():
    from brain.vln.executor import VLNExecutor
    assert VLNExecutor(None, None).room_hysteresis is False
    assert VLNExecutor(None, None, room_hysteresis=True).room_hysteresis is True
    assert VLNPlanner(False).room_hysteresis is False


# ------------------------------------------------------------------ fix 9: navigation verbs the VLN gate missed (INC-20261201-08)
@pytest.mark.parametrize("t", ["make your way to the toolbox", "find your way to room C", "proceed to the kitchen",
                               "travel to room B", "approach the red box", "head over to the chair"])
def test_nav_lexicon(t):
    assert might_be_nav(t, extended=True)


def test_nav_lexicon_default_unchanged():
    assert not might_be_nav("make your way to the toolbox")
    assert not might_be_nav("what time is it?", extended=True)
    assert not might_be_nav("where is the toolbox?", extended=True)
    assert not might_be_nav("can you reach the mannequin", extended=True)      # a question (testset c3_08): answer, don't walk
    assert not might_be_nav("Return to the start.", extended=True)             # return_home stays with the general planner


def test_nav_lexicon_agent():
    off, _ = _agent(VLNPlanner(False))
    assert off.say("make your way to the toolbox").reply == "Sorry, I did not understand that."
    pl = VLNPlanner(False)
    pl.nav_lexicon = True
    on, be = _agent(pl)
    r = on.say("make your way to the toolbox")
    assert "toolbox" in r.reply and on.vln_last is not None and on.vln_last.ok


# ------------------------------------------------------------------ fix 10: "passing X" said after the goal (keyword fallback)
def test_passing_after_goal():
    w = _vworld()
    assert keyword.parse(SWAPPED_TEXT, w) is None
    d = keyword.parse(SWAPPED_TEXT, w, passing_after_goal=True)
    assert [s["action"] for s in d["steps"]] == ["pass", "stop"]
    assert d["steps"][0]["target"]["object"]["class"] == "mannequin" and d["steps"][1]["target"]["object"]["class"] == "box"


def test_passing_after_goal_keeps_explicit_order():
    w = _vworld()
    assert keyword.parse("go to the yellow box, then go past the mannequin", w, passing_after_goal=True) is None


# ------------------------------------------------------------------ fix 11: the repair note is not said to the user (INC-20261201-09)
ENDS_PASS = {"kind": "go", "steps": [{"action": "pass", "target": _obj("toolbox")}], "avoid": []}


def test_repair_note_hidden():
    pl = VLNPlanner(FakeLLM(ENDS_PASS))
    pl.repair_final_pass = True
    a, _ = _agent(pl)
    assert a.say("go to the toolbox").reply.startswith("repaired:")
    pl2 = VLNPlanner(FakeLLM(ENDS_PASS))
    pl2.repair_final_pass = pl2.quiet_repair = True
    b, _ = _agent(pl2)
    r = b.say("go to the toolbox").reply
    assert "repaired" not in r and "toolbox" in r


def test_new_fixes_registered():
    from brain.eval.vln_hook import FIXES
    from brain.ros.vln_eval_runner import VLN_FIXES
    for f in ("goal_role", "room_hysteresis", "nav_lexicon", "passing_after_goal", "quiet_repair"):
        assert f in FIXES and f in VLN_FIXES


# ------------------------------------------------------------------ after the v2 root cause: raw of ACCEPTED plans + goal check on re-plans
def test_record_accepted_off_by_default():
    pl = VLNPlanner(FakeLLM(RIGHT))
    assert pl.plan(SWAPPED_TEXT, _vworld()).ok
    assert pl.record_accepted is False and pl.model_accepted == []
    from brain.ros.vln_eval_runner import planner_counts
    assert "model_accepted" not in planner_counts(pl)                      # episode records unchanged with the flag off


def test_record_accepted_keeps_the_model_raw_even_when_repaired():
    pl = VLNPlanner(FakeLLM(ENDS_PASS))
    pl.repair_final_pass = pl.record_accepted = True
    p = pl.plan("go to the toolbox", _vworld())
    assert p.ok and p.repaired
    (e,) = pl.model_accepted
    assert e["kind"] == "accepted" and json.loads(e["raw"]) == ENDS_PASS and e["repaired"] is True
    assert json.loads(e["used"])["steps"][-1]["action"] == "stop"
    from brain.ros.vln_eval_runner import planner_counts
    assert planner_counts(pl)["model_accepted"] == pl.model_accepted


def test_report_lists_used_model_answers():
    from brain.vln.gazebo_eval import report_used_answers
    rows = report_used_answers([{"id": "x1", "planner": {"model_accepted": [{"kind": "accepted", "raw": '{"kind": "go"}', "repaired": False}]}},
                                {"id": "x2", "planner": {}}])
    assert any("x1" in r and '{"kind": "go"}' in r for r in rows) and not any("x2" in r for r in rows)
    assert report_used_answers([{"id": "x2", "planner": {}}]) == []


def test_replan_validates_with_goal_role(monkeypatch):
    from brain.vln import executor as E
    a, be = _agent(VLNPlanner(False))
    from brain.vln.world import VLNWorld
    w = VLNWorld.from_backend(be)
    raw = json.dumps({"kind": "go", "steps": [{"action": "enter", "target": {"room": "room B"}}], "avoid": []})
    plan = validate(raw, "go to room B", w)
    seen = []
    real = E.validate

    def spy(*args, **kw):
        seen.append(kw)
        return real(*args, **kw)
    monkeypatch.setattr(E, "validate", spy)
    for goal_role in (False, True):
        seen.clear()
        ex = E.VLNExecutor(be, lambda: VLNWorld.from_backend(be), goal_role=goal_role)
        calls = iter([E.VLNResult(False, "WRONG_ROOM", "x"), None])
        monkeypatch.setattr(ex, "_walk", lambda p, w: next(calls))
        monkeypatch.setattr(ex, "_arrive", lambda p, w: E.VLNResult(True, "ARRIVED", "ok"))
        assert ex.run(plan, raw, "go to room B").ok
        assert seen and seen[-1].get("goal_role", False) is goal_role


def test_agent_passes_goal_role_to_the_executor(monkeypatch):
    from brain.vln import executor as E
    got = {}
    orig = E.VLNExecutor.__init__

    def init(self, *a, **kw):
        got.update(kw)
        orig(self, *a, **kw)
    monkeypatch.setattr(E.VLNExecutor, "__init__", init)
    pl = VLNPlanner(False)
    pl.goal_role = True
    a, _ = _agent(pl)
    a.say("go to room B")
    assert got.get("goal_role") is True
