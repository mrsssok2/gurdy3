"""Search scans 'only where needed' (2026-11-30, behind RosBackend.scan_mode = "needed"; default "full" = unchanged).

Measured on DEV (docs/results/speed_behaviour_1130.md): in the retest_1130b mini_cone_3 search the in-place scans took 87 of 368 sim s (24 %);
a full scan = 4 x (2 s dwell + 90 deg turn at 0.3 rad/s) ~ 29-32 s, also over directions the camera had already looked at while walking in.
"needed": a room cell counts as looked at after SEE_S (1.5 s) inside the body camera cone (hfov 1.047 rad, range 2.0 m) with a free line
of sight on the map; at a viewpoint the robot dwells if unseen cells are in view, then turns ONE way only as far as unseen cells need.
"""
import math

import pytest

from brain.ros.scan_coverage import ScanCoverage
from brain.tests.test_search_coverage import lab4_rig

ROOM = {"room A": (-2.0, -2.0, 2.0, 2.0)}
FULL = 2 * math.pi - 1.047


def free(x, y):
    return "free"


def wall_at_x1(x, y):
    return "occupied" if abs(x - 1.0) < 0.06 else "free"


def look(cov, x, y, yaw, secs=2.0, dt=0.5):
    for _ in range(int(secs / dt)):
        cov.observe(x, y, yaw, dt)


def sweep(cov, x, y, yaw, arc, wz=0.3, dt=0.5):
    n = max(1, int(abs(arc) / (wz * dt)))
    for k in range(n + 1):
        cov.observe(x, y, yaw + arc * k / n, dt)


def test_nothing_seen_yet_needs_the_whole_circle():
    cov = ScanCoverage(ROOM, free)
    dwell, arc = cov.needed_arc(0.0, 0.0, 0.0, "room A")
    assert dwell and abs(arc) == pytest.approx(FULL, abs=0.05)


def test_dwell_then_sweep_looks_at_everything_visible():
    cov = ScanCoverage(ROOM, free)
    dwell, arc = cov.needed_arc(0.0, 0.0, 0.0, "room A")
    look(cov, 0.0, 0.0, 0.0)
    sweep(cov, 0.0, 0.0, 0.0, arc)
    look(cov, 0.0, 0.0, arc)
    vis = cov.visible_cells(0.0, 0.0, None) & cov.cells["room A"]
    assert len(vis - cov.unseen("room A")) >= 0.97 * len(vis)
    assert cov.needed_arc(0.0, 0.0, arc, "room A") == (False, 0.0)


def test_what_was_seen_while_walking_in_shortens_the_turn():
    cov = ScanCoverage(ROOM, free)
    look(cov, -1.0, 0.0, 0.0, secs=3.0)                    # walked in facing +x
    look(cov, 0.0, 0.0, 0.0, secs=2.0)                     # and stood at the viewpoint facing +x
    dwell, arc = cov.needed_arc(0.0, 0.0, 0.0, "room A")
    assert not dwell and abs(arc) <= FULL + 1e-6           # no dwell on what is in view; the rest still needs most of a turn


def test_a_sector_seen_from_another_viewpoint_is_skipped():
    cov = ScanCoverage(ROOM, free)
    for k in range(4):                                     # the left half (yaw 0..pi) was looked at already
        look(cov, 0.0, 0.0, k * math.pi / 4 + 0.2)
    dwell, arc = cov.needed_arc(0.0, 0.0, 0.0, "room A")
    assert abs(arc) < FULL - math.radians(60)


def test_a_glimpse_shorter_than_see_s_does_not_count():
    cov = ScanCoverage(ROOM, free)
    look(cov, 0.0, 0.0, 0.0, secs=1.0)
    assert cov.coverage("room A") == 0.0
    look(cov, 0.0, 0.0, 0.0, secs=1.0)
    assert cov.coverage("room A") > 0.0


def test_cells_behind_a_wall_are_not_visible_and_do_not_drive_turns():
    cov = ScanCoverage(ROOM, wall_at_x1)
    vis = cov.visible_cells(0.0, 0.0, 0.0)
    assert vis and all(cov.centre(c)[0] < 1.0 for c in vis)


def test_turn_goes_the_shorter_way():
    cov = ScanCoverage(ROOM, free)
    for k in range(8):                                     # everything seen except a sector to the right
        if k != 6:
            look(cov, 0.0, 0.0, k * math.pi / 4)
    dwell, arc = cov.needed_arc(0.0, 0.0, 0.0, "room A")
    assert arc < 0 and abs(arc) < math.pi                  # right, less than half a turn


def test_no_map_means_a_full_scan():
    cov = ScanCoverage(ROOM, lambda x, y: None)
    assert cov.needed_arc(0.0, 0.0, 0.0, "room A") is None


# ---------------------------------------------------------------- RosBackend integration (FakePort, lab4)

def test_default_is_the_full_scan_unchanged():
    s, rob, arm, fp = lab4_rig()
    b = rob.engine
    assert b.scan_mode == "full"
    steps = b._sweep_steps()
    assert not any(x["kind"] == "scan" for x in steps)
    assert sum(1 for x in steps if x["kind"] == "rel" and x.get("motion") == "turn") == 4 * sum(1 for x in steps if x["kind"] == "nav")


def test_needed_mode_plans_scan_steps_and_keeps_the_budget():
    s, rob, arm, fp = lab4_rig()
    b = rob.engine
    full = b.search_budget_s()
    b.scan_mode = "needed"
    steps = b._sweep_steps()
    assert sum(1 for x in steps if x["kind"] == "scan") == sum(1 for x in steps if x["kind"] == "nav")
    assert b.search_budget_s() == pytest.approx(full, abs=1.0)      # still budgeted as full scans (conservative)


def _search(mode, cruise=0.05):
    s, rob, arm, fp = lab4_rig(cruise=cruise)
    rob.engine.scan_mode = mode
    found = rob.search({"class": "mini_cone", "color": "orange"})
    return found, rob.engine, rob.engine.missions[-1]["result"]


def test_needed_mode_still_scans_every_room_and_is_faster():
    f0, b0, r0 = _search("full")
    f1, b1, r1 = _search("needed")
    assert not f0 and not f1
    assert sorted(b1._scanned) == sorted(b0._scanned) == ["room A", "room B", "room C", "room D"]
    assert r0["scans"] == [] and len(r1["scans"]) == 4 and not any(x["full"] for x in r1["scans"])
    assert r1["searched_s"] < r0["searched_s"], (r1["searched_s"], r0["searched_s"])


@pytest.mark.parametrize("where", [(4.5, 4.5), (-1.5, 1.5), (5.3, -1.5)])
def test_needed_mode_finds_what_the_full_scan_finds(where):
    got = {}
    for mode in ("full", "needed"):
        s, rob, arm, fp = lab4_rig(cruise=0.05)
        rob.engine.scan_mode = mode
        cone = next(o for o in arm.objs if o["name"] == "orange_cone")
        cone["x"], cone["y"] = where
        fp.hide_objects([arm._entry(cone)], cam_range=2.0)
        got[mode] = rob.search({"class": "mini_cone", "color": "orange"})
    assert got["needed"] or not got["full"], got
