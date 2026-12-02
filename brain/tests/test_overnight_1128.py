"""scripts/overnight_1128.sh in DRY_RUN (stubs: no Docker / Gazebo / training): block order, cone-stage failure, the switch
decision, RESUME after an interruption (finished fetch tries + a made decision are not redone), redaction; and the
decision rule of scripts/p9b_v32_decide.py."""
import importlib.util
import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TOK = "dryTOKEN_" + "q8Wn3Lp7Zk2Rt5Vx9Ys4Mb1"


def run(tmp_path, out=None, **env):
    out = out or tmp_path / "out"
    e = {**os.environ, "DRY_RUN": "1", "DRY_TOKEN": TOK, **{k: str(v) for k, v in env.items()}}
    p = subprocess.run(["bash", str(ROOT / "scripts/overnight_1128.sh"), "--out", str(out)], cwd=ROOT, env=e,
                       capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stdout[-2000:] + p.stderr[-2000:]
    ev = [json.loads(x) for x in (out / "events.jsonl").read_text().splitlines()]
    return out, ev, (out / "summary.md").read_text(), (out / "run.log").read_text()


def tries(out):
    return [json.loads(x) for x in (out / "fetch/tries.jsonl").read_text().splitlines()]


def no_token(out):
    for f in out.rglob("*"):
        if f.is_file():
            assert TOK.encode() not in f.read_bytes(), f


def test_full_flow_cone_then_fetch_x15(tmp_path):
    node = ROOT / "ros2_ws/src/gurdy_perception/gurdy_perception/detector_node.py"
    before = node.read_text()                       # the dry run must never edit the runtime detector (was: hard-coded det_v31_s,
    out, ev, md, log = run(tmp_path)                # which broke when the real overnight_1128 run switched it to det_v32_s)
    assert [e["block"] for e in ev if e["type"] == "block_start"] == ["cone", "fetch"]
    st = [json.loads(x)["stage"] for x in (out / "cone/stages.jsonl").read_text().splitlines()]
    assert st == ["make", "render", "train", "eval", "report", "decide"]
    assert len(tries(out)) == 15 and all(t["status"] == "ran" for t in tries(out))
    assert "**all** | **15/15**" in md and "Decision: runtime detector = `det_v31_s`" in md and "kept det_v31_s" in md
    assert "det_v32_s on COLOURED cones (v3.2 test sets) | 83.0 %" in md
    no_token(out)
    assert node.read_text() == before


def test_switch_decision_is_reported(tmp_path):
    out, ev, md, log = run(tmp_path, DRY_CONE_DECISION="switch", SKIP_FETCH=1)
    assert "Decision: runtime detector = `det_v32_s`** (SWITCHED" in md


def test_a_failed_cone_stage_stops_the_block_but_not_the_fetch(tmp_path):
    out, ev, md, log = run(tmp_path, DRY_CONE_FAIL="train")
    skip = next(e for e in ev if e["type"] == "block_skip")
    assert skip["block"] == "cone" and skip["at"] == "train" and "stage train failed" in skip["reason"]
    assert "cone train: exit code 1" in md and not (out / "cone/decision.json").exists()
    assert len(tries(out)) == 15


def test_resume_skips_finished_tries_and_the_decision(tmp_path):
    cone = tmp_path / "cone_outd"
    out, ev, md, log = run(tmp_path, CONE_OUTD=cone, DRY_START_FAIL="4,5,6")       # 3 tries, then 3 failed starts: block skipped
    assert [t["status"] for t in tries(out)] == ["ran"] * 3 + ["start_failed"] * 3
    assert (cone / "decision.json").exists()
    out, ev, md, log = run(tmp_path, out=out, CONE_OUTD=cone)                       # same --out: resume
    assert "a) already decided (resume)" in log and log.count("a) make rc=") == 1  # no cone stage ran again
    for i in ("small_box_1", "small_box_2", "small_box_3"):
        assert f"b) {i}: done before (resume), skipped" in log
    ran = {t["id"] for t in tries(out) if t["status"] == "ran"}
    assert len(ran) == 15
    assert "started 2 time(s) (RESUMED" in md and "**all** | **15/15**" in md
    no_token(out)


def test_deadline_skips_the_cone_block(tmp_path):
    out, ev, md, log = run(tmp_path, DEADLINE_H="1.0", SKIP_FETCH=1)
    assert any(e["type"] == "block_skip" and e["block"] == "cone" and e["reason"] == "deadline" for e in ev)


# ---- scripts/p9b_v32_decide.py
def decide_mod():
    spec = importlib.util.spec_from_file_location("p9b_v32_decide", ROOT / "scripts/p9b_v32_decide.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.mark.parametrize("acc,new,ref,onnx,switch", [
    (True, 0.80, 0.85, True, True),          # 0.80 >= 0.9 x 0.85 = 0.765
    (True, 0.70, 0.85, True, False),         # cone recall not recovered
    (False, 0.85, 0.85, True, False),        # acceptance failed
    (True, 0.85, 0.85, False, False),        # no ONNX
    (True, None, 0.85, True, False),         # no measurement = no switch
])
def test_decision_rule(acc, new, ref, onnx, switch):
    D = decide_mod()
    d = D.decide({"det_v32_s": acc}, {"recall_all": new}, {"recall_all": ref}, onnx)
    assert d["switch"] is switch and d["model"] == ("det_v32_s" if switch else "det_v31_s")
    assert bool(d["why_not"]) is (not switch)


def test_apply_switches_and_keeps_the_rollback(tmp_path, monkeypatch):
    D = decide_mod()
    node = tmp_path / "detector_node.py"
    node.write_text('x = 1\nDEFAULT_MODEL = "det_v31_s.onnx"  # old\ny = 2\n')
    monkeypatch.setattr(D, "NODE", node)
    assert D.apply("det_v31_s") is False and "det_v31_s.onnx\"  # old" in node.read_text()
    assert D.apply("det_v32_s") is True
    txt = node.read_text()
    assert 'DEFAULT_MODEL = "det_v32_s.onnx"' in txt and "rollback: model:=det_v31_s.onnx" in txt and txt.endswith("y = 2\n")


def test_only_runs_the_named_tries_and_skip_cone(tmp_path):
    ids = "small_box_1 mini_cone_1 mini_cone_3 mini_toolbox_1 mini_toolbox_2 mini_toolbox_3"     # the 2026-11-29 targeted retest
    out, ev, md, log = run(tmp_path, ONLY=ids, SKIP_CONE=1)
    assert sorted(t["id"] for t in tries(out)) == sorted(ids.split())          # in plan order
    assert [e["block"] for e in ev if e["type"] == "block_start"] == ["fetch"]
    assert "**all** | **6/6**" in md


# ---------------------------------------------------------------- per-try limit in SIM time (INC-20261130-01)

def test_try_limit_is_search_max_plus_margin_in_sim_seconds():
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import fetch_sim_limit as F
    from brain.ros.fetch_robot import FetchConfig
    assert F.search_max_s() == FetchConfig().search_max_s == 2400.0
    assert F.limit_s() == FetchConfig().search_max_s + 600
    assert F.clock_sim("header {\n}\nsim {\n  sec: 346\n  nsec: 500000000\n}\nreal {\n  sec: 1827\n}\n") == 346.5
    assert F.clock_sim("") is None


def test_the_harness_has_no_wall_clock_try_timeout():
    s = (ROOT / "scripts/overnight_1128.sh").read_text()
    assert 'say "$cmd" "$TRY_TIMEOUT_S"' not in s and "TRY_TIMEOUT_S=${TRY_TIMEOUT_S:-1800}" not in s
    assert 'SIM_LIMIT_S=$(python3 scripts/fetch_sim_limit.py limit "$SIM_MARGIN_S")' in s


def test_a_normal_try_records_sim_limit_used_wall_and_ratio(tmp_path):
    out, ev, md, log = run(tmp_path, ONLY="mini_cone_3", SKIP_CONE=1)
    t, = tries(out)
    assert t["stop"] == "none" and t["sim_limit_s"] == 3000.0 and t["search_max_s"] == 2400.0 and t["sim_margin_s"] == 600.0
    assert t["sim_used_s"] is not None and "wall_s" in t and "sim_ratio" in t
    assert "per-try limit: 3000 SIM s (search_max_s 2400 + margin 600)" in log
    assert "Per-try limit (SIM time" in md and "| mini_cone_3 | 3000 (2400 + 600) |" in md and "**all** | **1/1**" in md


def test_a_try_is_stopped_by_the_sim_limit_not_by_wall_time(tmp_path):
    # 500 sim s per clock read: 3000 sim s pass within a few reads; the wall clock is irrelevant
    out, ev, md, log = run(tmp_path, ONLY="mini_cone_3", SKIP_CONE=1, DRY_SAY_HANG="mini_cone_3", DRY_SIM_STEP=500, HANG_S=600)
    t, = tries(out)
    assert t["stop"] == "sim_limit" and t["sim_used_s"] > 3000 and t["sim_used_s"] <= 3500
    assert t["reply"].startswith("TIMEOUT after") and "limit 3000 sim s" in t["reply"]
    assert t["reply_after_estop"].startswith("I did not find it")
    assert "**all** | **0/1**" in md and "sim limit (e-stop)" in md and "timeout before any grasp attempt" in md   # criteria unchanged


def test_a_stopped_sim_clock_trips_the_wall_hang_guard(tmp_path):
    out, ev, md, log = run(tmp_path, ONLY="mini_cone_3", SKIP_CONE=1, DRY_SAY_HANG="mini_cone_3", DRY_SIM_FREEZE=1, HANG_S=1)
    t, = tries(out)
    assert t["stop"] == "hang" and t["sim_used_s"] == 0.0 and t["reply"].startswith("TIMEOUT (hang guard)")
    assert "hang guard: sim clock stopped" in md


def test_a_slow_but_moving_sim_is_never_cut_by_wall_time(tmp_path):
    # 1 sim s per read and a 1 s hang guard: the clock keeps moving, so only the sim limit may end the try
    out, ev, md, log = run(tmp_path, ONLY="mini_cone_3", SKIP_CONE=1, DRY_SAY_HANG="mini_cone_3", DRY_SIM_STEP=100, HANG_S=1)
    t, = tries(out)
    assert t["stop"] == "sim_limit"


def _preflight(tmp_path, det_dir):
    e = {**os.environ, "DRY_RUN": "1", "DRY_TOKEN": TOK, "MODEL_CHECK": "1", "DETECTOR_DIR": str(det_dir)}
    return subprocess.run(["bash", str(ROOT / "scripts/overnight_1128.sh"), "--out", str(tmp_path / "out")], cwd=ROOT, env=e,
                          capture_output=True, text=True, timeout=300)


def test_a_missing_detector_model_stops_the_run_before_any_try(tmp_path):
    """INC-20261202-01: a worktree without the (gitignored) ONNX ran 8 fetch tries with a dead detector."""
    (tmp_path / "det").mkdir()
    p = _preflight(tmp_path, tmp_path / "det")
    assert p.returncode == 1 and "missing" in p.stdout
    assert not (tmp_path / "out/fetch/tries.jsonl").exists()


def test_a_present_detector_model_passes_the_preflight(tmp_path):
    d = tmp_path / "det"; d.mkdir()
    name = next(l for l in (ROOT / "ros2_ws/src/gurdy_perception/gurdy_perception/detector_node.py").read_text().splitlines()
                if l.startswith("DEFAULT_MODEL = ")).split('"')[1]
    (d / name).write_bytes(b"x")
    assert _preflight(tmp_path, d).returncode == 0
