"""scripts/gt_track.py: GT poses over time during a fetch try (INC-20261129-04). The parser takes gz.msgs.Pose_V protobuf TEXT
(zero fields omitted, like gt_pose() in scripts/lib_fetch_run.sh); not run against a live Gazebo yet."""
import importlib.util
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("gt_track", ROOT / "scripts/gt_track.py")
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)


def pose_v(stamp, models):
    out = [f"header {{\n  stamp {{\n    sec: {int(stamp)}\n    nsec: {int(round((stamp % 1) * 1e9))}\n  }}\n}}"]
    for name, (x, y, z, q) in models.items():
        qs = "\n".join(f"    {k}: {v}" for k, v in zip("xyzw", q) if v != 0)
        ps = "\n".join(f"    {k}: {v}" for k, v in zip("xyz", (x, y, z)) if v != 0)
        out.append(f'pose {{\n  name: "{name}"\n  id: 7\n  position {{\n{ps}\n  }}\n  orientation {{\n{qs}\n  }}\n}}')
    return "\n".join(out) + "\n"


def q_roll(deg):                       # rotation about x
    h = math.radians(deg) / 2
    return (math.sin(h), 0.0, 0.0, math.cos(h))


def test_parse_standing_and_on_its_side():
    txt = pose_v(431.5, {"gurdy": (0.38, 2.66, 0.108, (0, 0, 0, 1)), "f_yellow_mini_toolbox": (0.1, 2.3, 0.0, (0, 0, 0, 1)),
                         "lab_wall": (1, 1, 1, (0, 0, 0, 1))})
    d = G.parse_pose_info(txt, keep=lambda n: n == "gurdy" or n.startswith("f_"))
    assert d["sim"] == 431.5 and set(d["poses"]) == {"gurdy", "f_yellow_mini_toolbox"}
    assert d["poses"]["f_yellow_mini_toolbox"] == [0.1, 2.3, 0.0, 0.0, 0.0]
    side = G.parse_pose_info(pose_v(440.0, {"f_yellow_mini_toolbox": (0.109, 2.233, 0.025, q_roll(90))}))
    assert abs(side["poses"]["f_yellow_mini_toolbox"][4] - 90.0) < 0.2


def test_first_disturbance_and_phase():
    S = [{"sim": t, "poses": {"f_t": p, "gurdy": [0.3, 2.5, 0.1, 0.8, 0.0]}} for t, p in
         [(430.0, [0.1, 2.3, 0.0, 0.0, 0.0]), (431.0, [0.1, 2.3, 0.0, 0.0, 0.0]), (432.0, [0.12, 2.27, 0.02, 0.1, 55.0])]]
    d = G.first_disturbance(S, "f_t")
    assert d["sim_before"] == 431.0 and d["sim"] == 432.0 and d["tilt_deg"] == 55.0 and d["robot"][0] == 0.3
    rec = {"t": 433.0, "approach": "done", "t_nav_start": 400.0, "t_nav_done": 420.0, "t_turn_done": 428.0,
           "t_backup_done": 431.5, "t_reapproach_done": 433.0}
    assert G.phase_of(432.0, [rec]) == "re-approach (walk to the grasp zone)"
    assert G.phase_of(425.0, [rec]) == "turn round"
    assert G.phase_of(440.0, [rec, {"t": 450.0, "align": "OCCLUDED"}]) == "wrist alignment / grasp"
    assert G.phase_of(460.0, [rec, {"t": 450.0, "align": "ALIGNED"}]) == "after the approach (alignment / grasp / lift)"
    assert G.phase_of(390.0, [rec]) == "unknown (no phase stamps cover it)"           # before any approach
    assert G.first_disturbance(S[:2], "f_t") is None


def test_harness_starts_and_stops_the_sampler_per_try_but_never_in_dry_run():
    src = (ROOT / "scripts/overnight_1128.sh").read_text()
    start = src.index('python3 scripts/gt_track.py "$raw/gt_track.jsonl"')
    assert 'DRY_RUN:-0}" != 1 ] && [ "${GT_TRACK:-1}" = 1 ]' in src[start - 200:start]
    assert src.index('kill -TERM "$gtp"') > src.index('at5=$(gt_pose "$model")')


def test_approach_lateral_report_reproduces_the_toolbox_falls():
    import pytest
    if not (ROOT / "docs/results/data/retest_1129/fetch/mini_toolbox_3/chat/attempts_align.jsonl").exists():
        pytest.skip("fetch logs not in this checkout")
    spec2 = importlib.util.spec_from_file_location("alr", ROOT / "scripts/approach_lateral_report.py")
    A = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(A)
    rs = [r for r in A.rows(ROOT / "docs/results/data") if "cube_gui" not in r["try"]]
    tb = {r["try"]: r for r in rs if r["class"] == "mini_toolbox"}
    assert tb["retest_1129/fetch/mini_toolbox_3"]["fell"] and tb["overnight_1128/fetch/mini_toolbox_2"]["fell"]
    assert sum(1 for r in rs if r["fell"]) == 2                   # nothing else fell over
    assert abs(A.REAR_FOOT[0] + 0.229) < 0.002 and abs(A.REAR_FOOT[1] - 0.169) < 0.002


def test_stream_mode_keeps_one_message_per_period_and_skips_the_rest(tmp_path):
    """Default mode: ONE subscription; 200 messages arrive in ~1 s, with period 0.25 s only a handful are parsed and written
    (poll mode -- one gz process per sample -- halved the sim speed in retest_1129b_r1)."""
    import json
    import sys
    msgs = "".join(pose_v(10.0 + 0.01 * k, {"gurdy": (0.01 * k, 0.0, 0.108, (0, 0, 0, 1)),
                                           "f_red_cube": (1.2, -1.4, 0.0, (0, 0, 0, 1)), "wall_3": (1, 1, 1, (0, 0, 0, 1))})
                   for k in range(200))
    src = tmp_path / "msgs.txt"
    src.write_text(msgs)
    feeder = [sys.executable, "-c", "import sys,time\nfor ln in open(sys.argv[1]):\n    sys.stdout.write(ln)\n    "
              "sys.stdout.flush()\n    time.sleep(0.0004)", str(src)]
    out = tmp_path / "gt.jsonl"
    G.stream_loop(str(out), 0.25, "lab4_fetch", "x", {"gurdy"}, cmd=feeder)
    rows = [json.loads(x) for x in out.read_text().splitlines()]
    assert 2 <= len(rows) <= 60                                         # a fraction of the 200 messages
    gaps = [b["wall"] - a["wall"] for a, b in zip(rows[:-2], rows[1:-1])]   # the last row = the stream's end
    assert all(g >= 0.25 - 0.02 for g in gaps), gaps                    # never more than one kept message per period
    assert all(set(r["poses"]) == {"gurdy", "f_red_cube"} for r in rows)
    sims = [r["sim"] for r in rows]
    assert sims == sorted(sims) and sims[0] == 10.0                     # each kept message parsed whole, in order
