"""FetchSession candidates use the tolerant colour match (INC-20261129-05): the real robot's objects carry their semantic-map track
(colour votes); an orange cone confirmed as 'brown' is still 'the orange mini cone', an exactly-orange one wins."""
from types import SimpleNamespace

from brain.fetch.mock import Obj
from brain.fetch.session import FetchSession


def robot(*objs):
    return SimpleNamespace(objects={o.name: o for o in objs}, known={o.name for o in objs})


def cone(name, color, votes, x=1.0):
    o = Obj(name, "mini_cone", color, x, 0.5, 0.03, True)
    o.track = {"color": color, "colors": votes}
    return o


def candidates(r, color):
    s = FetchSession.__new__(FetchSession)
    s.r = r
    return [o.name for o in s._candidates({"class": "mini_cone", "color": color})]


def test_brown_confirmed_orange_cone_is_a_candidate():
    assert candidates(robot(cone("obj1", "brown", {"brown": 17, "orange": 3})), "orange") == ["obj1"]


def test_exact_colour_wins_and_brown_stays_exact():
    r = robot(cone("obj1", "brown", {"brown": 17, "orange": 3}), cone("obj2", "orange", {"orange": 9}, x=-1.0))
    assert candidates(r, "orange") == ["obj2"]
    assert candidates(r, "brown") == ["obj1"]


def test_no_votes_no_tolerance():
    assert candidates(robot(cone("obj1", "brown", {"brown": 20, "orange": 1})), "orange") == []          # 1 vote < VOTES_MIN 2
    o = Obj("obj3", "mini_cone", "brown", 1.0, 0.5, 0.03, True)                       # mock object: no track, no votes
    assert candidates(robot(o), "orange") == []


def test_reply_uses_the_asked_colour_after_a_tolerant_match():
    """retest_1129b_r2: 'pick up the orange mini cone' -> 'I picked up the brown mini cone ...' (the track's argmax colour)."""
    from brain.fetch.replies import describe
    o = cone("obj7", "brown", {"brown": 32, "orange": 15})
    s = FetchSession.__new__(FetchSession)
    s._said_color = {}
    s._note_said(o, "orange")
    assert describe(o, s._said_color) == "the orange mini cone"
    assert describe(o) == "the brown mini cone"                      # without the note: unchanged
    s._note_said(cone("obj9", "orange", {"orange": 3}), None)        # no colour asked: nothing noted
    assert "obj9" not in s._said_color


def test_asked_colour_kept_when_the_track_colour_flips_after_an_exact_match():
    """overnight_1129 mini_cone_2: chosen while the track said orange (6 / 2), reply after the votes flipped to brown (23 / 55)."""
    from brain.fetch.replies import describe
    o = cone("obj8", "orange", {"orange": 6, "brown": 2})
    s = FetchSession.__new__(FetchSession)
    s._said_color = {}
    s._note_said(o, "orange")                                        # exact at choice time
    o.color, o.track = "brown", {"color": "brown", "colors": {"orange": 23, "brown": 55}}
    assert describe(o, s._said_color) == "the orange mini cone"


def test_outcome_reply_passes_the_note_through():
    from brain.fetch.machine import Outcome
    from brain.fetch.replies import outcome_reply
    o = cone("obj7", "brown", {"brown": 32, "orange": 15})
    out = Outcome("holding", obj="obj7", where="room C", confirmed={"picked"})
    assert outcome_reply(out, {"obj7": o}, said={"obj7": "orange"}).startswith("I picked up the orange mini cone in room C")
