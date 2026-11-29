"""Fetch search on lab4 (INC-20261129-10, overnight_1129 mini_cone_3): the room sweep A -> B -> D -> C ran out of its time estimate on
the leg to room C (468 s at a modelled 0.10 m/s; the measured legs ran at 0.025-0.035 m/s straight-line), while the cone - 0.2 m into
room C, behind the A/C wall - had been seen only as an UNCONFIRMED track (6 orange sightings at 2.3-2.6 m through the D-C doorway).

Rules tested here (FakePort, lab4_fetch places + lab4 walls, no ROS):
  1. coverage: the search does not end on its time estimate while rooms of the sweep are still unscanned (hard cap search_max_s);
  2. an unconfirmed track of the asked class + colour gets a closer look before the search gives up;
  3. rooms are ordered by path distance on the map (doors), ties broken explicitly (preferred rooms, then name);
  4. the time estimate uses the measured search speed.
"""
import json
import math
from types import SimpleNamespace

import pytest

from brain.ros.fetch_robot import FetchConfig
from brain.tests.test_ros_fetch import rig

# lab4 (scripts/gen_world_lab4.py): outer box [-2, 6] x [-2, 6], dividers x = 2 and y = 2, 1.0 m doorways:
# A-B x=2 y=-0.7, B-D y=2 x=4.0, D-C x=2 y=4.2, C-A y=2 x=-0.7 (a ring A-B-D-C-A)
DOORS = {"A-B": ("x", 2.0, -0.7), "B-D": ("y", 2.0, 4.0), "D-C": ("x", 2.0, 4.2), "C-A": ("y", 2.0, -0.7)}


def lab4_walls(closed=()):
    w = [(-2, -2, 6, -2), (6, -2, 6, 6), (6, 6, -2, 6), (-2, 6, -2, -2)]
    for axis, lo, hi, door in (("x", -2, 2, "A-B"), ("x", 2, 6, "D-C"), ("y", -2, 2, "C-A"), ("y", 2, 6, "B-D")):
        c = DOORS[door][2]
        segs = [(lo, hi)] if door in closed else [(lo, c - 0.5), (c + 0.5, hi)]
        for a, b in segs:
            w.append((2.0, a, 2.0, b) if axis == "x" else (a, 2.0, b, 2.0))
    return w


def lab4_rig(cruise=0.10, closed=(), **cfg):
    s, rob, arm, fp = rig(unseen={"orange_cone"})
    fp.walls = lab4_walls(closed)
    fp.cruise = cruise
    fp.reveal = []
    rob.engine._grid_cache = None                 # built before the walls were drawn
    rob.cfg = FetchConfig(**cfg)
    return s, rob, arm, fp


def sweep_rooms(b):
    return [x["name"] for x in b._sweep_steps() if x["kind"] == "nav" and " view " not in x["name"]]


# ---------------------------------------------------------------- 3. path distance + tie-break

def test_path_distance_goes_through_the_doors():
    s, rob, arm, fp = lab4_rig()
    b = rob.engine
    d_ac = b._path_len((0.0, 0.0), (0.0, 4.0))            # through the C-A doorway (x -1.2..-0.2), not through the wall: > 4.0 m
    assert 4.0 < d_ac <= 4.7                             # (the grid hugs the doorway edge: ~4.03-4.1)
    d_cone = b._path_len((0.0, 0.0), (0.8, 2.2))          # 2.34 m straight, but behind the A/C wall
    assert d_cone > 3.0
    fp.walls = []
    b._grid_cache = None
    assert abs(b._path_len((0.0, 0.0), (0.8, 2.2)) - math.hypot(0.8, 2.2)) < 0.3


@pytest.mark.parametrize("closed,order", [(("C-A",), ["room A", "room B", "room D", "room C"]),
                                          (("A-B",), ["room A", "room C", "room D", "room B"])])
def test_order_follows_the_path_not_the_straight_line(closed, order):
    """Straight-line distances are the same in both maps (B and C both 4.0 m from A): only the path can tell them apart."""
    s, rob, arm, fp = lab4_rig(closed=closed)
    assert sweep_rooms(rob.engine) == order


def test_ring_tie_is_broken_explicitly():
    s, rob, arm, fp = lab4_rig()
    b = rob.engine
    assert sweep_rooms(b) == ["room A", "room B", "room D", "room C"]          # B and C tie on the path too: by name
    b._sweep_prefer = {"room C"}                                               # a prior (unconfirmed sighting there) wins the tie
    assert sweep_rooms(b) == ["room A", "room C", "room D", "room B"]


def test_no_map_falls_back_to_the_straight_line():
    s, rob, arm, fp = lab4_rig()
    fp.map_cell = lambda x, y: None
    rob.engine._grid_cache = None
    assert rob.engine._path_len((0.0, 0.0), (0.0, 4.0)) == pytest.approx(4.0 * rob.engine.SEARCH_PATH_FACTOR)


# ---------------------------------------------------------------- 1. coverage

def test_slow_legs_every_room_is_scanned_past_the_estimate():
    """overnight_1129 legs: 0.025-0.035 m/s. The estimate is passed, the sweep still finishes every room."""
    s, rob, arm, fp = lab4_rig(cruise=0.012)          # slower than the estimate's speed: the legs alone overrun it
    found = rob.search({"class": "mini_cone", "color": "orange"})
    lim = next(x["search_limit_s"] for x in rob.log if "search_limit_s" in x)
    m = rob.engine.missions[-1]
    assert not found and sorted(rob.engine._scanned) == ["room A", "room B", "room C", "room D"]
    assert m["result"]["searched_s"] > lim                                       # ran past the estimate, on purpose
    assert m["result"]["searched_s"] < rob.cfg.search_max_s
    assert m["result"]["rooms_scanned"] == ["room A", "room B", "room D", "room C"]


def test_cover_off_keeps_the_old_time_limit():
    s, rob, arm, fp = lab4_rig(cruise=0.012, search_cover=False)
    rob.search({"class": "mini_cone", "color": "orange"})
    assert "room C" not in rob.engine._scanned


def test_hard_cap_still_ends_the_search():
    s, rob, arm, fp = lab4_rig(cruise=0.005, search_max_s=600.0)
    rob.search({"class": "mini_cone", "color": "orange"})
    m = rob.engine.missions[-1]
    assert m["result"]["searched_s"] <= 600.0 + 5 and "room C" not in rob.engine._scanned


# ---------------------------------------------------------------- 2. follow-up look at an unconfirmed track

CONE = {"id": 7, "class": "mini_cone", "x": 0.8, "y": 2.2, "z": 0.0, "color": "orange", "colors": {"orange": 6}, "hits": 6,
        "score": 0.79, "sigma_m": 0.05}


def cone3_rig(**kw):
    """The overnight_1129 mini_cone_3 scene: the cone only CONFIRMS within 1.5 m; from further away it is a candidate (6 hits)."""
    s, rob, arm, fp = lab4_rig(**kw)
    cone = next(o for o in arm.objs if o["name"] == "orange_cone")       # the fake world's own (unseen) orange cone, moved there
    cone["x"], cone["y"] = CONE["x"], CONE["y"]
    fp.hide_objects([arm._entry(cone)], cam_range=1.5)
    fp.hide_candidates([CONE], cam_range=3.5)
    return s, rob, arm, fp


def test_candidate_gets_a_closer_look_and_is_found():
    s, rob, arm, fp = cone3_rig(search_cover=False, search_timeout_s=300.0)      # the old cut: ends before room C
    found = rob.search({"class": "mini_cone", "color": "orange"})
    m = rob.engine.missions[-1]
    assert found, m["result"]
    look = m["result"]["followed_up"][0]
    assert (look["x"], look["y"]) == (0.8, 2.2) and look["hits"] == 6
    g = fp.goals[max(fp.goals)]                                                # the last Nav2 goal = the closer-look stand point
    assert math.hypot(g["x"] - 0.8, g["y"] - 2.2) == pytest.approx(rob.engine.LOOK_DIST_M, abs=0.01)


def test_candidate_never_confirmed_is_reported_honestly():
    s, rob, arm, fp = lab4_rig(search_cover=False, search_timeout_s=300.0)
    fp.hide_candidates([CONE], cam_range=3.5)                                  # a candidate, but no real cone there
    found = rob.search({"class": "mini_cone", "color": "orange"})
    r = rob.engine.missions[-1]["result"]
    assert not found and len(r["followed_up"]) == 1 and r["object"] is None
    from brain.agent.templates import _finished
    text = _finished({"tool": "find", **r})
    assert "did not find it" in text and "closer look" in text and "Found" not in text


@pytest.mark.parametrize("cand", [dict(CONE, color="green", colors={"green": 6}), dict(CONE, **{"class": "traffic_cone"}),
                                  dict(CONE, hits=1, colors={"orange": 1})])
def test_other_colour_class_or_a_single_hit_is_not_followed(cand):
    s, rob, arm, fp = lab4_rig(search_cover=False, search_timeout_s=300.0)
    fp.hide_candidates([cand], cam_range=3.5)
    rob.search({"class": "mini_cone", "color": "orange"})
    assert rob.engine.missions[-1]["result"]["followed_up"] == []


def test_a_candidate_from_before_the_search_puts_its_room_first_on_a_tie():
    s, rob, arm, fp = lab4_rig()
    fp.candidates = [dict(CONE, last_seen=0.0, first_seen=0.0, confirmed=False)]
    rob.engine.find(object={"class": "mini_cone", "color": "orange"}, max_time_s=900, cover_max_s=2400)
    t = rob.engine.task
    names = [x["name"] for x in ([t.cur] if t.cur else []) + t.steps if x["kind"] == "nav" and " view " not in x["name"]]
    assert names[:2] == ["room A", "room C"]


# ---------------------------------------------------------------- 4. honest time estimate

def test_estimate_matches_the_measured_full_sweep():
    """overnight_1129 mini_cone_3 measured (sim s): goal A + scan 41, A->B 109, scan 32, B->D 160, scan 32, D->C ~130 (94 s
    covered 2.6 m), scan ~32 = ~536 s for the four rooms. The bare estimate (no margin) must be within 25 % of that."""
    s, rob, arm, fp = lab4_rig()
    bare = rob.engine.search_budget_s(factor=1.0, extra_s=0.0)
    assert 0.75 * 536 <= bare <= 1.25 * 536, bare


# ---------------------------------------------------------------- detector JSON + port

def test_rclpy_port_reads_candidates():
    rp = pytest.importorskip("brain.ros.rclpy_port")
    port = rp.RclpyPort.__new__(rp.RclpyPort)
    port._objects, port._candidates = None, None
    port._on_objects(SimpleNamespace(data=json.dumps({"objects": [{"id": 1}], "candidates": [{"id": 2, "confirmed": False}]})))
    assert port.semantic_objects() == [{"id": 1}] and port.semantic_candidates() == [{"id": 2, "confirmed": False}]
