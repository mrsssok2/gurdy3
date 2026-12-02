"""A search with a dead detector must not report 'not found' (INC-20261202-01: 8 needed-scans fetch tries ran with detector_node dead at
launch; the robot said 'I did not find it ... I looked all around' / 'I don't know any orange mini cone').

Flag `RosBackend.detector_check` (default OFF = unchanged): at the end of a live search that found nothing, the backend checks that the
detector published a processed frame (`detector/boxes`, port `detector_frame_t()`) within DETECTOR_STALE_S sim seconds. If not, the
result carries `detector_down` and the reply says the detector isn't running instead of 'not found'. FakePort, no ROS."""
import re
from pathlib import Path

from brain.agent.templates import _finished
from brain.tests.test_search_coverage import lab4_rig

ROOT = Path(__file__).resolve().parents[2]
CONE = {"class": "mini_cone", "color": "orange"}


def search(detector, check=True, **kw):
    s, rob, arm, fp = lab4_rig(search_cover=False, search_timeout_s=300.0, **kw)
    rob.engine.detector_check = check
    if detector == "running":
        fp.detector_frame_t = lambda: fp.now()
    elif detector == "stale":
        t_dead = fp.now()                                  # last frame at the start of the search, then silence
        fp.detector_frame_t = lambda: t_dead
    else:
        fp.detector_frame_t = lambda: None                 # never published (the INC-20261202-01 case)
    found = rob.search(dict(CONE))
    return found, rob.engine.missions[-1]["result"], s, rob, fp


def test_flag_is_off_by_default():
    from brain.ros.backend import RosBackend
    assert RosBackend.detector_check is False


def test_flag_off_keeps_the_old_reply_even_with_a_dead_detector():
    found, r, *_ = search("never", check=False)
    assert not found and "detector_down" not in r
    assert _finished({"tool": "find", **r}).startswith("I did not find it after")


def test_running_detector_keeps_not_found():
    found, r, *_ = search("running")
    assert not found and not r.get("detector_down")
    assert "did not find it" in _finished({"tool": "find", **r})


def test_never_published_says_the_detector_is_not_running():
    found, r, *_ = search("never")
    assert not found and r["detector_down"] is True
    text = _finished({"tool": "find", **r})
    assert "detector isn't running" in text and "can't say whether" in text
    assert "did not find" not in text and "looked all around" not in text


def test_a_detector_that_stopped_during_the_search_counts_as_down():
    found, r, *_ = search("stale")
    assert r["detector_down"] is True and r["detector_last_frame_s"] is not None


def test_a_port_without_the_method_counts_as_down_when_the_flag_is_on():
    s, rob, arm, fp = lab4_rig(search_cover=False, search_timeout_s=300.0)
    rob.engine.detector_check = True
    assert rob.engine.detector_running() is False


def test_fetch_reply_says_the_detector_is_not_running_instead_of_i_dont_know():
    _, _, s, rob, fp = search("never")
    rob.engine.detector_check = True
    reply = s.handle("pick up the orange mini cone")
    assert "detector isn't running" in reply and "I don't know any" not in reply


def test_fetch_reply_unchanged_with_the_flag_off():
    _, _, s, rob, fp = search("never", check=False)
    reply = s.handle("pick up the orange mini cone")
    assert "I don't know any orange mini cone" in reply


def test_rclpy_port_records_detector_frames():
    src = (ROOT / "brain/ros/rclpy_port.py").read_text()
    assert re.search(r'create_subscription\(String, "detector/boxes"', src) and "def detector_frame_t" in src


def test_run_text_has_the_flag_default_off():
    src = (ROOT / "brain/ros/run_text.py").read_text()
    assert '"--search-detector-check"' in src and "detector_check = True" in src
