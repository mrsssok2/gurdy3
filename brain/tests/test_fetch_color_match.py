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
    assert candidates(robot(cone("obj1", "brown", {"brown": 20, "orange": 1})), "orange") == []
    o = Obj("obj3", "mini_cone", "brown", 1.0, 0.5, 0.03, True)                       # mock object: no track, no votes
    assert candidates(robot(o), "orange") == []
