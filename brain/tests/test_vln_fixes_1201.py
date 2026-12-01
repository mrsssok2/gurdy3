"""Fixes 1-5 after blind VLN v1 (docs/results/vln_blind_v1_rootcause.md, INC-20261201-01..05). Every fix is behind a
default-OFF flag; each section checks (a) the old behaviour with the flag off and (b) the fixed behaviour with it on."""
import json

import pytest

from brain.agent.graph import Agent
from brain.agent.llm import KeywordLLM
from brain.mock import MockBackend, gazebo_lab4
from brain.tools import ToolLayer
from brain.vln import keyword
from brain.vln.planner import VLNPlanner, vln_json_schema


def _agent(planner, stop_goal=False):
    be = MockBackend(gazebo_lab4("lab4_vln"))
    be.x, be.y, be.yaw = 0.0, 0.0, 0.0
    for o in be.world.objects:
        be._sight(o)
    a = Agent(ToolLayer(be), KeywordLLM(be.known_places), vln=planner)
    a.stop_goal = stop_goal
    return a, be


def _vworld():
    from brain.vln.gazebo_eval import gt_world, load_suite
    return gt_world(load_suite("brain/eval/vln_episodes_dev.yaml"))


class FakeLLM:
    def __init__(self, answer):
        self.answer, self.users = answer, []

    def __call__(self, system, user):
        self.system = system
        self.users.append(json.loads(user.split(": ", 1)[1]))
        return self.answer if isinstance(self.answer, str) else json.dumps(self.answer)


# ------------------------------------------------------------------ fix 1: "stop near X" is a goal (INC-20261201-01)
from brain.vln.stopgoal import is_stop_goal  # noqa: E402


@pytest.mark.parametrize("t", ["stop near the barrel", "stop next to the blue barrel", "Stop at the red box.", "stop beside the chair",
                               "stop between the toolbox and the chair", "stop to the left of the blue barrel", "stop in room C",
                               "stop in the kitchen", "please stop near the fire extinguisher", "halt next to the mannequin"])
def test_stop_goal_phrases(t):
    assert is_stop_goal(t, {"kitchen": "room D"})


@pytest.mark.parametrize("t", ["stop", "Stop!", "stop now", "stop at once", "stop it", "stop here", "stop there",
                               "stop right there", "stop near the wall", "stop in place", "stop everything", "stop, go to room B",
                               "emergency stop near the barrel", "stop moving", "don't stop near the barrel", "stop at all costs",
                               "stop near me", "stop in front of you", "freeze"])
def test_not_stop_goal(t):
    assert not is_stop_goal(t, {"kitchen": "room D"})


def test_stop_near_barrel_flag_off_is_estop():
    a, be = _agent(VLNPlanner(False))
    r = a.say("stop near the barrel")
    assert r.reply.startswith("Stopped.")


def test_stop_near_barrel_flag_on_goes_to_vln():
    a, be = _agent(VLNPlanner(False), stop_goal=True)
    r = a.say("stop near the barrel")
    assert not r.reply.startswith("Stopped.")
    assert a.vln.last_plan is not None and a.vln.last_plan.error == "AMBIGUOUS"
    assert abs(be.x) < 0.01 and abs(be.y) < 0.01


def test_stop_goal_needs_vln():
    a, be = _agent(None, stop_goal=True)
    assert a.say("stop near the red barrel").reply.startswith("Stopped.")


def test_stop_goal_while_moving_is_still_a_stop():
    a, be = _agent(VLNPlanner(False), stop_goal=True)
    assert be.go_to(place="room B").ok and be.task is not None
    r = a.say("stop next to the red barrel")
    assert r.reply.startswith("Stopped.")
    assert be.task is None


@pytest.mark.parametrize("t", ["stop", "stop now", "Stop!", "halt", "freeze"])
def test_plain_stop_unchanged_with_flag(t):
    a, be = _agent(VLNPlanner(False), stop_goal=True)
    assert a.say(t).reply.startswith("Stopped.")


# ------------------------------------------------------------------ fix 2: multi-word class names in the pre-filter (INC-20261201-02)
def test_prefilter_fire_extinguisher():
    w = _vworld()
    assert keyword.unknown_landmark("go to the fire extinguisher", w) == "fire"                       # old behaviour (flag off)
    assert keyword.unknown_landmark("go to the fire extinguisher", w, phrases=True) is None
    assert keyword.unknown_landmark("go to the traffic cone in room D", w, phrases=True) is None
    assert keyword.unknown_landmark("go past the fire to room B", w, phrases=True) == "fire"            # 'fire' alone stays unknown
    assert keyword.unknown_landmark("go past the sofa", w, phrases=True) == "sofa"


def test_planner_vocab_phrases_flag():
    w = _vworld()
    off = VLNPlanner(False)
    assert off.plan("go to the fire extinguisher", w).error == "UNKNOWN_LANDMARK"
    on = VLNPlanner(False)
    on.vocab_phrases = True
    p = on.plan("go to the fire extinguisher", w)
    assert p is not None and p.ok and p.waypoints[-1]["landmark"]["class"] == "fire_extinguisher"
    p = on.plan("go to the fire extinguisher in room D", w)
    assert p is not None and p.error == "LANDMARK_NOT_FOUND"


# ------------------------------------------------------------------ fix 3: via rooms + no silent hand-off (INC-20261201-03)
def test_keyword_via_first():
    w = _vworld()
    assert keyword.parse("go to room D through room C", w) is None
    d = keyword.parse("go to room D through room C", w, via_first=True)
    assert [s["action"] for s in d["steps"]] == ["pass", "enter"]
    assert d["steps"][0]["target"] == {"room": "room C"} and d["steps"][1]["target"] == {"room": "room D"}
    pl = VLNPlanner(False)
    pl.via_first = True
    p = pl.plan("go to room D through room C", w)
    assert p.ok and p.rooms == ["room A", "room C", "room D"]
    d = keyword.parse("go to room D via room B", w, via_first=True)
    assert [s["target"].get("room") for s in d["steps"]] == ["room B", "room D"]


def test_strict_handoff():
    w = _vworld()
    bad = FakeLLM({"kind": "go", "steps": [{"action": "enter", "target": {"room": "room D"}}]})   # drops room C
    off = VLNPlanner(bad)
    assert off.plan("go to room D after room C", w) is None                       # the general planner would take the text
    on = VLNPlanner(FakeLLM(bad.answer))
    on.strict_handoff = True
    p = on.plan("go to room D after room C", w)
    assert p is not None and not p.ok and p.error == "NOT_PLANNED" and p.reply
    assert on.plan("what is in room B?", w) is None                               # not navigation: unchanged
    assert on.plan("hello there", w) is None


def test_strict_handoff_one_place_unchanged():
    w = _vworld()
    on = VLNPlanner(FakeLLM("not json"), fallback=False)
    on.strict_handoff = True
    assert on.plan("go to room D quickly please", w) is None                       # one named place: the general planner may do it


def test_agent_does_not_walk_on_not_planned():
    pl = VLNPlanner(FakeLLM({"kind": "go", "steps": [{"action": "enter", "target": {"room": "room C"}}]}))
    pl.strict_handoff = True
    a, be = _agent(pl)
    r = a.say("go to room D after room C")
    assert pl.last_plan.error == "NOT_PLANNED"
    assert be.task is None and abs(be.x) < 0.01 and not r.calls


# ------------------------------------------------------------------ fix 4: one refusal code for every layer (INC-20261201-04)
def test_verdict_codes():
    from brain.agent.refusal_codes import code_of
    assert code_of([{"outcome": "none", "rule": "unknown_room"}]) == "UNKNOWN_ROOM"
    assert code_of([{"outcome": "none", "rule": "unknown_noun"}]) == "UNKNOWN_LANDMARK"
    assert code_of([{"outcome": "none", "rule": "vln"}]) is None
    assert code_of([]) is None


def test_agent_unknown_room_verdict():
    a, be = _agent(VLNPlanner(False))
    r = a.say("go to room Q")
    from brain.agent.refusal_codes import code_of
    assert code_of(r.verdicts) == "UNKNOWN_ROOM"


def test_score_codes_from_verdicts():
    from brain.vln import gazebo_eval as G
    suite = G.load_suite("brain/eval/vln_episodes_dev.yaml")
    w = G.gt_world(suite)
    ep = {"id": "x", "text": "go to room Q", "expect": {"error": "UNKNOWN_ROOM"}}
    rec = {"status": "ok", "gt_traj": [[0, 0.0, 0.0, 0.0], [5, 0.0, 0.0, 0.0]], "plan": None, "result": None,
           "verdict_code": "UNKNOWN_ROOM"}
    assert not G.score_episode(ep, rec, w)["answer_ok"]                                   # frozen scoring (flag off)
    assert G.score_episode(ep, rec, w, codes_from_verdicts=True)["answer_ok"]


def test_error_codes_doc_lists_every_code():
    from pathlib import Path

    from brain.vln.gazebo_eval import ERROR_CODES
    doc = Path("docs/vln_answer_codes.md").read_text()
    for c in ERROR_CODES:
        assert f"`{c}`" in doc, c


# ------------------------------------------------------------------ fix 5: avoid by code + route/final schema (INC-20261201-05)
def test_avoid_by_code():
    w = _vworld()
    llm = FakeLLM({"kind": "go", "steps": [{"action": "enter", "target": {"room": "room D"}}]})
    pl = VLNPlanner(llm, fallback=False)
    pl.avoid_by_code = True
    p = pl.plan("go to room D but stay out of room B", w)
    assert "room B" not in llm.users[-1] and "room D" in llm.users[-1]
    assert p is not None and p.ok and p.avoid == ["room B"] and "room B" not in p.rooms


def test_avoid_by_code_off_unchanged():
    w = _vworld()
    llm = FakeLLM({"kind": "go", "steps": [{"action": "enter", "target": {"room": "room D"}}]})
    pl = VLNPlanner(llm, fallback=False)
    assert pl.plan("go to room D but stay out of room B", w) is None            # AVOID_DROPPED, as before
    assert llm.users[-1] == "go to room D but stay out of room B"


def test_avoid_by_code_target_in_avoided_room_still_refused():
    w = _vworld()
    pl = VLNPlanner(FakeLLM({"kind": "go", "steps": [{"action": "enter", "target": {"room": "room C"}}]}), fallback=False)
    pl.avoid_by_code = True
    p = pl.plan("go to room C without going through room C", w)
    assert p is not None and p.error == "IMPOSSIBLE"


def test_route_final_schema():
    s = vln_json_schema(route_final=True)
    assert s["properties"]["route"]["items"]["properties"]["action"]["enum"] == ["pass", "enter"]
    assert s["properties"]["final"]["properties"]["action"]["enum"] == ["enter", "stop"]
    assert s["properties"]["route"]["maxItems"] == 5
    w = _vworld()
    llm = FakeLLM({"kind": "go", "route": [{"action": "pass", "target": {"object": {"class": "chair"}}}],
                   "final": {"action": "stop", "target": {"object": {"class": "barrel", "color": "red"}}}})
    pl = VLNPlanner(llm, fallback=False)
    pl.route_final = True
    p = pl.plan("go past the chair and stop near the red barrel", w)
    assert p is not None and p.ok and p.waypoints[-1]["kind"] == "stop"
    assert "route" in llm.system and '"final"' in llm.system
    assert json.loads(pl.last_raw)["steps"][-1]["action"] == "stop"            # the executor's re-plan sees the normal format


def test_route_final_none_kind():
    w = _vworld()
    pl = VLNPlanner(FakeLLM({"kind": "none"}), fallback=False)
    pl.route_final = True
    assert pl.plan("go to room D", w) is None


def test_defaults_off():
    pl = VLNPlanner(False)
    assert not any([pl.vocab_phrases, pl.via_first, pl.strict_handoff, pl.avoid_by_code, pl.route_final])
    a, _ = _agent(pl)
    assert a.stop_goal is False


# ------------------------------------------------------------------ fix 6 (prep, Gazebo check queued): landmark re-observation (b09)
class _Port:
    def __init__(self, cands):
        self.cands = cands

    def semantic_candidates(self):
        return self.cands


class _Be:
    def __init__(self, cands):
        self.p = _Port(cands)


def test_candidate_reobservation_rules():
    from brain.vln.executor import VLNExecutor
    L = {"id": 1011, "class": "chair", "color": "", "x": 4.3, "y": 3.9}
    ex = VLNExecutor(_Be([{"class": "chair", "x": 4.6, "y": 4.2, "last_seen": 12.0, "confirmed": False}]), lambda: None, confirm_candidates=True)
    assert ex._candidate_seen(L, since=10.0)
    assert not ex._candidate_seen(L, since=13.0)                                    # seen before the last leg started
    ex.b = _Be([{"class": "chair", "x": 5.6, "y": 3.9, "last_seen": 12.0}])
    assert not ex._candidate_seen(L, since=10.0)                                    # 1.3 m away
    ex.b = _Be([{"class": "barrel", "x": 4.3, "y": 3.9, "last_seen": 12.0}])
    assert not ex._candidate_seen(L, since=10.0)                                    # other class
    ex.b = _Be([{"class": "barrel", "color": "blue", "x": 4.3, "y": 3.9, "last_seen": 12.0}])
    assert not ex._candidate_seen({**L, "class": "barrel", "color": "red"}, since=10.0)


def test_fix6_defaults_off_and_plumbed(monkeypatch):
    from brain.vln import executor as E
    ex = E.VLNExecutor(_Be([]), lambda: None)
    assert ex.confirm_dwell_s == 0.0 and ex.confirm_candidates is False
    seen = {}
    real = E.VLNExecutor.__init__

    def spy(self, *a, **k):
        seen.update(k)
        real(self, *a, **k)
    monkeypatch.setattr(E.VLNExecutor, "__init__", spy)
    pl = VLNPlanner(False)
    pl.confirm_dwell_s, pl.confirm_candidates = 2.5, True
    a, be = _agent(pl)
    a.say("go to room C")
    assert seen.get("confirm_dwell_s") == 2.5 and seen.get("confirm_candidates") is True
