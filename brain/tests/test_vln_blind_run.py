"""scripts/vln_blind_run.sh + brain/vln/blind_brief.py (user decisions 2026-11-30, blind v1): frozen config + commit recorded
before the start, quiet gate, suite only passed on (never read here), a brief with totals + failure codes only."""
import json
import os
import subprocess
from pathlib import Path

from brain.vln import blind_brief as B
from brain.vln import gazebo_eval as G

ROOT = Path(__file__).resolve().parents[2]
SECRET = "go_past_the_purple_elephant_to_room_Q"      # stands for anything in a suite: must never reach the brief / launcher log


def _env(tmp_path, **kw):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GPU_LOCK")}
    la = tmp_path / "loadavg"
    la.write_text("0.5 0.5 0.5 1/1 1\n")
    env.update({"GPU_LOCK": str(tmp_path / "lock"), "LOADAVG_FILE": str(la), "POLL_S": "0.1", "QUIET_S": "0", "LOG_EVERY_S": "0",
                **{k: str(v) for k, v in kw.items()}})
    return env


def _run(tmp_path, suite, **kw):
    run = tmp_path / "run"
    r = subprocess.run(["bash", "scripts/vln_blind_run.sh", str(suite), "t_blind"], cwd=ROOT, env=_env(tmp_path, RUN_DIR=run, **kw),
                       capture_output=True, text=True, timeout=60)
    return r, run


def _tracked_clean():
    return not subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def _fake_eval(tmp_path):
    """A stand-in for vln_eval.sh: records its env, writes a scored run with one pass, one refusal, one wrong answer."""
    f = tmp_path / "fake_eval.sh"
    scores = [{"id": "e1", "text": SECRET, "reply": SECRET, "kind": "nav", "success": True, "planner": {}},
              {"id": "e2", "text": SECRET, "reply": SECRET, "kind": "nav", "success": False, "refused": "AVOID_DROPPED",
               "planner": {"model_errors": [{"kind": "rejected", "error": "AVOID_DROPPED", "raw": SECRET}]}},
              {"id": "e3", "text": SECRET, "kind": "answer", "answer_ok": False, "got": "OK", "expected": "UNKNOWN_LANDMARK", "planner": {}}]
    f.write_text(f'''#!/bin/bash
env | grep -E '^(MODEL|REPAIR_FINAL_PASS|PASS_THROUGH|LANDMARKS)=' | sort > "{tmp_path}/env.txt"; echo "$1" > "{tmp_path}/suite_arg.txt"
mkdir -p "$RUN_DIR"; echo "e1 {SECRET}"; echo "DONE 3/3" > "$RUN_DIR/status.txt"
cat > "$RUN_DIR/scores.json" <<'J'
{json.dumps(scores)}
J
echo '{{"n": 3, "n_nav": 2, "n_answer": 1, "success_rate": 0.5, "false_claims": 0, "plans_llm": 1}}' > "$RUN_DIR/summary.json"
echo "full report {SECRET}" > "$RUN_DIR/report.md"
''')
    f.chmod(0o755)
    return f


def test_full_flow_with_frozen_flags_and_a_brief_without_suite_content(tmp_path):
    if not _tracked_clean():
        import pytest
        pytest.skip("tracked files modified: the launcher refuses by design")
    suite = tmp_path / "suite.yaml"
    suite.write_text(SECRET)
    r, run = _run(tmp_path, suite, VLN_EVAL=_fake_eval(tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    fr = json.loads((run / "frozen.json").read_text())
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    assert fr["commit"] == head and len(fr["suite_sha256"]) == 64 and fr["landmarks"] == "gt" and fr["pass_through"] == 0
    assert (tmp_path / "env.txt").read_text().split() == ["LANDMARKS=gt", "MODEL=gurdy-sft-400", "PASS_THROUGH=0", "REPAIR_FINAL_PASS=1"]
    log = (run / "launcher.log").read_text()
    assert log.index("frozen config recorded before start") < log.index("quiet for 0 s") < log.index(" start\n")
    brief = (run / "brief.txt").read_text()
    assert "landmark positions from ground truth" in brief and "REFUSED:AVOID_DROPPED x1" in brief
    assert "WRONG_ANSWER:got=OK,expected=UNKNOWN_LANDMARK x1" in brief and "rejected:AVOID_DROPPED x1" in brief
    for text in (brief, log, r.stdout):
        assert SECRET not in text and "e1" not in text.split()
    assert SECRET in (run / "eval" / "report.md").read_text()             # the full report is there, for the user


def test_dry_run_and_refusals(tmp_path):
    r, _ = _run(tmp_path, tmp_path / "missing.yaml")
    assert r.returncode == 2 and "no suite file" in r.stdout
    if not _tracked_clean():
        return
    suite = tmp_path / "suite.yaml"
    suite.write_text(SECRET)
    r, run = _run(tmp_path, suite, DRY_RUN=1)
    assert r.returncode == 0 and "would run: env MODEL=gurdy-sft-400 REPAIR_FINAL_PASS=1 PASS_THROUGH=0 LANDMARKS=gt" in r.stdout


def test_failure_codes_carry_no_episode_content():
    assert B.failure_code({"kind": "nav", "success": True}) is None
    assert B.failure_code({"kind": "nav", "success": False, "timeout": True}) == "TIMEOUT"
    assert B.failure_code({"kind": "nav", "success": False, "code": "ARRIVED", "wrong_room": True}) == "FAIL:robot_code=ARRIVED,wrong_room"
    assert B.failure_code({"kind": "infra", "status": "hang", "id": SECRET}) == "INFRA:hang"


def test_gt_landmarks_are_labelled_in_the_full_report():
    md = G.report_md("t", [], {"n": 0}, {"model": "gurdy-sft-400", "landmarks": "gt"})
    assert "Landmark positions from ground truth" in md
    assert "Landmark positions" not in G.report_md("t", [], {"n": 0}, {"model": "keyword", "landmarks": "map"})
