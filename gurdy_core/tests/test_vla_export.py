"""VLA export (pure part, no LeRobot): recorded episodes -> per-frame state / action / images, selection, split."""
import json

import numpy as np
import pytest

from gurdy_core import demo_recorder as R
from gurdy_core import vla_export as X


def _ep(root, i, outcome="success", n=12, cls="can", seed=1, gaps=()):
    w = R.EpisodeWriter(root, i, {"object": f"o{i}", "class": cls, "instruction": "pick up the red can", "plan_seed": seed,
                                  "record_hz": 10.0}, encode=lambda rgb: b"x")
    img = np.zeros((2, 2, 3), np.uint8)
    for k in range(n):
        w.add(k * 0.1, [0.1 * k] * 5, [0.03, 0.02], None if k < 2 else [0.5] * 5, None if k < 3 else 4.0,
              None if k in gaps else img, img)
    w.close({"outcome": outcome})
    return w.dir


def test_select_success_only_and_seed_range(tmp_path):
    _ep(tmp_path / "chunk_1", 0)
    _ep(tmp_path / "chunk_1", 1, outcome="slipped")
    _ep(tmp_path / "chunk_2", 2, seed=12000)                 # never: held-out seed range
    _ep(tmp_path / "chunk_2", 3, n=5)                        # too short
    sel = X.select_episodes([tmp_path])
    assert [p.name for p in sel] == ["0000_o0"]
    s = X.selection_report([tmp_path])
    assert s == {"recorded": 4, "success": 3, "selected": 1, "rejected_seed": 1, "rejected_short": 1, "rejected_rate": 0,
                 "by_class": {"can": 1}}


def test_reject_wrong_row_rate(tmp_path):
    w = R.EpisodeWriter(tmp_path / "chunk_1", 0, {"object": "o", "class": "can", "plan_seed": 1, "record_hz": 10.0},
                        encode=lambda rgb: b"x")
    img = np.zeros((2, 2, 3), np.uint8)
    for k in range(30):
        w.add(k * 0.043, [0] * 5, [0, 0], None, None, img, img)          # 23 rows per sim s (wall-clock timer at RTF 0.43)
    w.close({"outcome": "success"})
    assert X.select_episodes([tmp_path]) == [] and X.selection_report([tmp_path])["rejected_rate"] == 1


def test_frames_state_action_fill(tmp_path):
    d = _ep(tmp_path, 0, gaps=(5,))
    fr = list(X.episode_frames(d))
    assert len(fr) == 12
    f0, f5 = fr[0], fr[5]
    assert f0["state"].dtype == np.float32 and f0["state"].shape == (6,)
    assert f0["state"][5] == pytest.approx(0.05)                          # gripper = finger opening sum (coupled fingers)
    assert np.allclose(f0["action"][:5], f0["state"][:5])                 # no command yet -> hold the measured pose
    assert f0["action"][5] == 0.0                                         # no gripper command yet
    assert np.allclose(fr[3]["action"], [0.5] * 5 + [4.0])
    assert f5["wrist"] == fr[4]["wrist"]                                  # missing frame -> previous image
    assert f0["task"] == "pick up the red can" and f0["t"] == 0.0


def test_frames_start_at_first_full_image_pair(tmp_path):
    d = _ep(tmp_path, 0, gaps=(0, 1))
    fr = list(X.episode_frames(d))
    assert len(fr) == 10 and fr[0]["t"] == pytest.approx(0.2)


def test_split_deterministic_by_name(tmp_path):
    names = [f"chunk_{c}/{i:04d}_x" for c in range(3) for i in range(100)]
    a, b = X.split(names, 0.1), X.split(names, 0.1)
    assert a == b and 15 <= len(a["val"]) <= 45 and len(a["train"]) + len(a["val"]) == 300
    assert not set(a["train"]) & set(a["val"])


def test_features_shape():
    f = X.lerobot_features(240, 320)
    assert f["observation.state"]["shape"] == (6,) and f["action"]["shape"] == (6,)
    assert f["observation.images.wrist"]["shape"] == (240, 320, 3) and f["observation.images.body"]["dtype"] == "video"
    assert X.lerobot_features(240, 320, videos=False)["observation.images.body"]["dtype"] == "image"


def test_camera_map_inc_20261203_05():
    import json

    import pytest

    from gurdy_core.vla_export import CAMERA_MAP, lerobot_features, rename_map_json, to_policy_keys
    assert CAMERA_MAP == {"observation.images.body": "observation.images.camera1",
                          "observation.images.wrist": "observation.images.camera2"}
    assert set(CAMERA_MAP) <= set(lerobot_features(240, 320)) and json.loads(rename_map_json()) == CAMERA_MAP
    pol = ["observation.images.camera1", "observation.images.camera2", "observation.images.camera3"]
    out = to_policy_keys({"observation.images.body": 1, "observation.images.wrist": 2, "observation.state": 3, "task": "x"}, pol)
    assert out == {"observation.images.camera1": 1, "observation.images.camera2": 2, "observation.state": 3, "task": "x"}
    with pytest.raises(KeyError):
        to_policy_keys({"observation.images.body": 1}, ["observation.images.top"])
