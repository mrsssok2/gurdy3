import json
import math

import numpy as np
import pytest

from gurdy_core import demo_recorder as R

INST = {"small_box": ["red_cube", "blue_cube"], "can": ["red_can", "blue_can"], "mini_cone": ["orange_cone"]}


def test_plan_is_seeded_in_range_and_never_uses_the_fixed_offsets():
    p = R.episode_plan(7, list(INST), INST, 40)
    assert p == R.episode_plan(7, list(INST), INST, 40)
    assert p != R.episode_plan(8, list(INST), INST, 40)
    for (cls, k), e in p.items():
        assert abs(e["offset"][0]) <= R.OFFSET_MAX and abs(e["offset"][1]) <= R.OFFSET_MAX
        assert all(abs(e["offset"][0] - a) > 0.005 or abs(e["offset"][1] - b) > 0.005 for a, b in R.HELDOUT_EXCLUDED)
        assert e["object"] == INST[cls][k % len(INST[cls])]
        assert (e["object_yaw"] is None) == (cls not in R.YAW_CLASSES)
        if e["object_yaw"] is not None:
            assert -math.pi <= e["object_yaw"] <= math.pi


@pytest.mark.parametrize("seed", [-1, 10000, 12345])
def test_plan_refuses_heldout_seed_range(seed):
    with pytest.raises(ValueError):
        R.episode_plan(seed, ["can"], INST, 1)


def test_instruction_and_deadline():
    assert R.instruction({"class": "small_box", "color": "red"}) == "pick up the red cube"
    assert R.instruction({"class": "mini_extinguisher"}) == "pick up the extinguisher"
    assert R.can_start(100, None, 1e9)
    assert R.can_start(100, 200, 100) and not R.can_start(100, 200, 101)


def test_writer_frames_steps_meta(tmp_path):
    w = R.EpisodeWriter(tmp_path, 3, {"object": "red_can", "class": "can"}, encode=lambda rgb: b"JPG" + bytes(rgb.shape[:1]))
    img = np.zeros((240, 320, 3), np.uint8)
    w.add(1.0, [0.1] * 5, [0.03, 0.03], [0.2] * 5, 3.0, img, img)
    w.add(1.1, [0.1] * 5, [0.03, 0.03], None, None, None, img)
    w.close({"outcome": "success", "time_s": 12.0})
    w.add(1.2, [0] * 5, [0, 0], None, None)                         # after close: ignored
    d = tmp_path / "0003_red_can"
    rows = [json.loads(x) for x in (d / "steps.jsonl").read_text().splitlines()]
    assert len(rows) == 2 and rows[0]["wrist"] == "wrist/00000.jpg" and rows[1]["wrist"] is None and rows[1]["q_cmd"] is None
    assert (d / "wrist/00000.jpg").exists() and (d / "body/00001.jpg").exists()
    m = json.loads((d / "meta.json").read_text())
    assert m["success"] is True and m["frames"] == 2 and m["class"] == "can"
    w2 = R.EpisodeWriter(tmp_path, 4, {"object": "x"}, encode=lambda rgb: b"")
    w2.close({"outcome": "slipped"})
    assert json.loads((tmp_path / "0004_x/meta.json").read_text())["success"] is False


def _ep(root, i, outcome, n=30, gap=False):
    w = R.EpisodeWriter(root, i, {"object": "o"}, encode=lambda rgb: b"x")
    img = np.zeros((2, 2, 3), np.uint8)
    for k in range(n):
        w.add(k * 0.1, [0] * 5, [0, 0], None, None, None if (gap and k % 2) else img, img)
    w.close({"outcome": outcome})


def test_smoke_verdict(tmp_path):
    for i in range(8):
        _ep(tmp_path / "a", i, "success")
    assert R.smoke_verdict(tmp_path / "a")["pass"] is True
    for i in range(10):
        _ep(tmp_path / "b", i, "success" if i < 5 else "slipped")
    v = R.smoke_verdict(tmp_path / "b")
    assert v["pass"] is False and "successes 5 < 6" in v["why_not"]
    for i in range(9):
        _ep(tmp_path / "c", i, "success", gap=(i == 0))
    assert R.smoke_verdict(tmp_path / "c")["pass"] is False                  # wrist frames missing in one episode
    assert R.smoke_verdict(tmp_path / "none")["pass"] is False               # missing data = fail


def test_row_due_on_sim_time():
    """INC-20261202-06: rows were taken by a WALL-clock timer (10 Hz wall = 23.5 rows per sim s at RTF 0.43); now a row is due
    when SIM time advanced by 1 / hz since the last row."""
    assert R.row_due(5.0, None, 10.0)
    assert not R.row_due(5.05, 5.0, 10.0) and R.row_due(5.1, 5.0, 10.0)
    assert not R.row_due(4.0, 5.0, 10.0)                                    # sim clock went back (reset): no row
