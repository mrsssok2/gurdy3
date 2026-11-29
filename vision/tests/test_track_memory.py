"""detector_node unconfirmed-track memory (ttl), checked on the committed fetch sighting logs (vision/replay_fetch_sightings.py).
2026-11-28: 10 -> 30 s (red cube, 11 good sightings in two passes 29 s apart, confirmed with 30 s, not 10 s, no false track added).
2026-11-29: 30 -> 60 s (INC-20261129-03: overnight_1128 mini_toolbox_1, 6 + 5 sightings ~58 s apart, never confirmed with 30 s;
all 45 fetch / smoke / demo-bring logs with a known target: targets 42 -> 43 of 45, false tracks 29 -> 30 (the extra one = a duplicate
of the real fire extinguisher 0.97 m off, demo_bring_1128_t1))."""
import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RUNS = [ROOT / "docs/results/data/smoke_1128b" / r for r in ("can_1", "can_2", "can_3", "cube")] + \
       [ROOT / "docs/results/data/smoke_1128/can_1"]


def node_default(name):
    src = (ROOT / "ros2_ws/src/gurdy_perception/gurdy_perception/detector_node.py").read_text()
    return float(re.search(rf'P\("{name}", ([0-9.]+)\)', src).group(1))


def replay(ttl):
    spec = importlib.util.spec_from_file_location("rfs", ROOT / "vision/replay_fetch_sightings.py")
    R = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(R)
    from gurdy_core.vision.semantic_map import SemanticMap
    out = {}
    for k, (run, t, log) in enumerate(R.runs(RUNS)):
        m = SemanticMap(**dict(R.NODE, ttl=ttl, min_hits=int(node_default("min_hits"))))
        for s in log:
            m.update(s["cls"], s["p"], s["score"], s["t"], range_m=s["range"], color=s.get("color", ""),
                     weight_scale=R.TRUNC_W if s.get("truncated") else 1.0)
        out[f"{k}:{run}/{t['id']}"] = R.grade(m, R.ground_truth(t))
    return out


def test_node_default_is_30_s_and_launch_passes_it():
    assert node_default("ttl") == 60.0
    launch = (ROOT / "ros2_ws/src/gurdy_bringup/launch/sim.launch.py").read_text()
    assert 'DeclareLaunchArgument("detector_ttl", default_value="60.0"' in launch and '"ttl": PythonExpression' in launch


@pytest.mark.skipif(not all((r / "fetch/tries.jsonl").exists() for r in RUNS), reason="smoke logs not in this checkout")
def test_replay_cube_confirmed_with_the_node_ttl_without_new_false_tracks():
    old, new = replay(10.0), replay(node_default("ttl"))
    assert len(new) == 5
    cube = "3:cube/small_box_1"
    assert not old[cube]["target"] and new[cube]["target"]
    assert new[cube]["target_label"] == "red small_box"
    assert all(g["target"] for g in new.values())                          # every try's target confirmed
    assert sum(g["false"] for g in new.values()) == sum(g["false"] for g in old.values())


OVERNIGHT = ROOT / "docs/results/data/overnight_1128"


@pytest.mark.skipif(not (OVERNIGHT / "fetch/mini_toolbox_1/chat/sightings.jsonl").exists(), reason="overnight_1128 logs not in this checkout")
def test_replay_toolbox_two_glimpses_58_s_apart_needs_60_s():
    spec = importlib.util.spec_from_file_location("rfs", ROOT / "vision/replay_fetch_sightings.py")
    R = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(R)
    from gurdy_core.vision.semantic_map import SemanticMap
    run, t, log = next((r, t, lg) for r, t, lg in R.runs([OVERNIGHT]) if t["id"] == "mini_toolbox_1")

    def graded(ttl):
        m = SemanticMap(**dict(R.NODE, ttl=ttl))
        for s in log:
            m.update(s["cls"], s["p"], s["score"], s["t"], range_m=s["range"], color=s.get("color", ""),
                     weight_scale=R.TRUNC_W if s.get("truncated") else 1.0)
        return R.grade(m, R.ground_truth(t))
    assert not graded(30.0)["target"]
    g = graded(node_default("ttl"))
    assert g["target"] and g["target_label"] == "yellow mini_toolbox" and g["false"] <= graded(30.0)["false"]


def test_demo_bring_dir_is_a_pseudo_try():
    spec = importlib.util.spec_from_file_location("rfs", ROOT / "vision/replay_fetch_sightings.py")
    R = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(R)
    import json
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "demo_x"
        (p / "raw/chat").mkdir(parents=True)
        (p / "result.json").write_text(json.dumps({"command": "bring me the blue can", "object_before": [-1.3, 0.3, 0, 0]}))
        (p / "raw/chat/sightings.jsonl").write_text(json.dumps({"cls": "can", "p": [-1.3, 0.3, 0], "score": 0.9, "t": 1, "range": 1}) + "\n")
        (run, t, log), = list(R.runs([p]))
        assert t["model"] == "f_blue_can" and t["can_before"] == "-1.3 0.3" and len(log) == 1
