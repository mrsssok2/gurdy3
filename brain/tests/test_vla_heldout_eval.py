"""VLA held-out eval: runner guards (static), report = totals only in the brief, grasp_test wiring (static: needs rclpy)."""
import json
import subprocess
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[2]


def test_runner_guards_and_order():
    s = (R / "scripts/vla_heldout_eval.sh").read_text()
    body = s[s.index("\nmain() {"):]
    for g in ("REFUSED: modified tracked files", "REFUSED: suite sha256 mismatch", "REFUSED: suite check failed",
              "REFUSED: the VLA inference check did not PASS", "REFUSED after the gate"):
        assert g in body
    assert body.index("frozen.json") < body.index("wait_quiet log") < body.index('gpu_lock_acquire "gurdy3:vla_heldout_eval"')
    assert 'RUNS=${RUNS:-"1 2"} CTRLS=${CTRLS:-"pipeline vla"}' in body and "for r in $RUNS; do" in body
    assert 'docker rm -f "$SRV"' in body and "pkill" not in s and "killall" not in s
    q = (R / "scripts/queue_vla_1203.sh").read_text()
    assert 'trap "touch' in q and "gpu_lock.sh run gurdy3:vla_prepare" in q
    assert q.index("vla_infer_check.sh run") < q.index("vla_heldout_eval.sh") and "ec2bcbf1a67b243b" in q


def test_grasp_test_wiring():
    g = (R / "scripts/grasp_test.py").read_text()
    for s in ("--suite", "--controller", "_vla_rollout", "VE.window_outcome", "rig.seg_stop()", "VE.MAX_ROLLOUT_S", "VE.need_new_goal"):
        assert s in g
    assert 'grep -vxF "${ALLOW_CONTAINER:-__none__}"' in (R / "scripts/grasp_test.sh").read_text()


def test_report_brief_has_totals_only(tmp_path):
    for ctrl, succ in (("pipeline", 3), ("vla", 2)):
        d = tmp_path / f"{ctrl}_r1"
        d.mkdir()
        rows = [{"controller": ctrl, "run": "1", "case": f"secret{i}", "object": "red_cube", "outcome": "success" if i < succ else "missed",
                 "knocked": False, "window": {"best_window_s": 5.2, "top_rise": 0.04, "detail": ""}} for i in range(4)]
        (d / "tries.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    (tmp_path / "check.json").write_text(json.dumps({"pass": True}))
    subprocess.run([sys.executable, str(R / "scripts/vla_heldout_report.py"), str(tmp_path), "2", str(tmp_path / "check.json")],
                   check=True, capture_output=True)
    b = (tmp_path / "brief.txt").read_text()
    assert "pipeline: success 3/4" in b and "vla: success 2/4" in b and "secret" not in b and "red_cube" not in b
    assert "rule 1_success: FAIL" in b and "pipeline stays" in b and "secret0" in (tmp_path / "report.md").read_text()


def test_queue_smoke_before_heldout_and_no_marker_on_signal():
    q = (R / "scripts/queue_vla_1203.sh").read_text()
    assert q.index("vla_smoke_dev.yaml") < q.index('scripts/vla_heldout_eval.sh "$SUITE"')
    assert "smoke FAIL: held-out eval NOT started" in q and "trap 'trap - EXIT;" in q


def test_processor_device_follows_the_run():
    for f in ("scripts/vla_infer_check.py", "scripts/vla_server.py"):
        assert 'preprocessor_overrides={"device_processor": {"device": str(' in (R / f).read_text(), f


def test_queue_b_limits_order_and_marker():
    q = (R / "scripts/queue_vla_1203b.sh").read_text()
    body = q[q.index("\nmain() {"):]
    assert "step check 2700" in body and "step smoke 3600" in body and "step heldout 21600" in body
    assert body.index("AFTER_PIDS") < body.index("step check") < body.index("step smoke") < body.index("step heldout")
    assert "timeout --signal=INT --kill-after=120" in body and "docker rm -f gurdy3_agent gurdy3_vla_check gurdy3_vla_server gurdy3_grasp" in body
    assert "trap \"touch '$M'" in body and "trap 'trap - EXIT;" in body and "pkill" not in q
    d = (R / "docker/vla/Dockerfile.ldpath").read_text()
    assert 'ENV LD_LIBRARY_PATH=/home/ubuntu/.local/' in d and '/nvidia/cudnn/lib' in d and '/opt/conda' not in d.split('ENV')[1]
    for f in ("scripts/vla_infer_check.py", "scripts/vla_server.py"):
        assert "torch.autocast(" in (R / f).read_text()


def test_info_only_mode(tmp_path):
    e = (R / "scripts/vla_heldout_eval.sh").read_text()
    assert 'if [ "${INFO_ONLY:-0}" = 1 ]; then' in e and '"info_only": info == "1"' in e and "--info-only" in e
    q = (R / "scripts/queue_vla_info_1203.sh").read_text()
    body = q[q.index("\nmain() {"):]
    assert body.index("step smoke 3600 env INFO_ONLY=1") < body.index("smoke FAIL: STOP") < body.index("step heldout 21600 env INFO_ONLY=1")
    assert "20261203_125608/verdict.json" in q and "ec2bcbf1a67b243b" in q
    d = tmp_path / "vla_r1"
    d.mkdir()
    (d / "tries.jsonl").write_text(json.dumps({"controller": "vla", "run": "1", "case": "x", "outcome": "success", "knocked": False}) + "\n")
    subprocess.run([sys.executable, str(R / "scripts/vla_heldout_report.py"), str(tmp_path), "1", "/nonexistent", "--info-only"], check=True,
                   capture_output=True)
    b = (tmp_path / "brief.txt").read_text()
    assert b.startswith("INFO ONLY") and "the pipeline stays" in b and "false 'holding' claims: n/a" in b
