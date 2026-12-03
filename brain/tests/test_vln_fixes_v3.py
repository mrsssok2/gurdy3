"""Fixes 13-14 after blind VLN v3 (docs/results/vln_blind_v3_rootcause.md), both default OFF."""
from brain.vln.planner import VLNPlanner, drop_avoid_quantifier, might_be_nav
from brain.vln.world import VLNWorld

W = VLNWorld.lab4()
CASUAL = ["could you wander over to the office", "I'd like you in the living room please",
          "make for the toolbox, staying out of the living room"]


def _p(on):
    p = VLNPlanner(llm=None)
    p.nav_lexicon = True
    p.nav_lexicon_v3 = p.avoid_quantifier = on
    return p


def test_defaults_off():
    p = VLNPlanner(llm=None)
    assert p.nav_lexicon_v3 is False and p.avoid_quantifier is False


def test_casual_phrasings_route_only_with_the_flag():
    for t in CASUAL:
        assert not might_be_nav(t, extended=True)
        assert might_be_nav(t, extended=True, v3=True)
        assert _p(False).plan(t, W) is None
    assert "room B" in _p(True).plan(CASUAL[0], W).rooms[-1]
    assert _p(True).plan(CASUAL[1], W).rooms[-1] == "room C"
    p = _p(True).plan(CASUAL[2], W)
    assert p.ok and "room C" in p.avoid and "room C" not in p.rooms


def test_questions_and_non_moves_stay_out():
    for t in ["where would you wander if you could?", "I'd like you to tell me the battery level", "what is over to the left?"]:
        assert not might_be_nav(t, extended=True, v3=True), t


def test_avoid_quantifier():
    t = "go to the kitchen, avoiding both the office and the living room"
    assert drop_avoid_quantifier(t) == "go to the kitchen, avoiding the office and the living room"
    assert drop_avoid_quantifier("keep out of either room B or room C") == "keep out of room B or room C"
    assert drop_avoid_quantifier("both rooms are fine, go to room B") == "both rooms are fine, go to room B"
    off = _p(False).plan(t, W)
    assert off.ok and "room B" in off.rooms                       # blind v3 d25: walked INTO the avoided rooms
    on = _p(True).plan(t, W)
    assert not on.ok and on.error == "IMPOSSIBLE"


def test_registered_in_both_fix_lists():
    from brain.eval.vln_hook import FIXES
    from brain.ros.vln_eval_runner import VLN_FIXES
    for f in ("nav_lexicon_v3", "avoid_quantifier"):
        assert f in FIXES and f in VLN_FIXES
