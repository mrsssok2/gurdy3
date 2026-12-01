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


# ------------------------------------------------------------------ CONFIG=v2 (user decisions 2026-12-01, blind v2)
V2_FIXES = ["stop_goal", "vocab_phrases", "via_first", "strict_handoff", "avoid_by_code"]


def _fake_eval_v2(tmp_path, meta_fixes=" ".join(V2_FIXES), meta_codes="true"):
    """Like _fake_eval, plus the run's meta.json as vln_eval.sh would write it (vln_fixes / codes_from_verdicts)."""
    f = _fake_eval(tmp_path)
    s = f.read_text().replace("grep -E '^(MODEL|REPAIR_FINAL_PASS|PASS_THROUGH|LANDMARKS)='",
                              "grep -E '^(MODEL|REPAIR_FINAL_PASS|PASS_THROUGH|LANDMARKS|VLN_FIXES|CODES_FROM_VERDICTS)='")
    s += f'''echo '{{"vln_fixes": "{meta_fixes}", "codes_from_verdicts": {meta_codes}}}' > "$RUN_DIR/meta.json"\n'''
    f.write_text(s)
    return f


def test_v2_dry_run_records_fixes_and_scoring_in_frozen(tmp_path):
    if not _tracked_clean():
        import pytest
        pytest.skip("tracked files modified: the launcher refuses by design")
    suite = tmp_path / "suite.yaml"
    suite.write_text(SECRET)
    r, run = _run(tmp_path, suite, DRY_RUN=1, CONFIG="v2")
    assert r.returncode == 0, r.stdout + r.stderr
    fr = json.loads((run / "frozen.json").read_text())
    assert fr["config"] == "v2" and fr["vln_fixes"] == V2_FIXES and fr["route_final"] is False and fr["codes_from_verdicts"] is True
    assert fr["model"] == "gurdy-sft-400" and fr["repair_final_pass"] == 1 and fr["pass_through"] == 0 and fr["landmarks"] == "gt"
    assert f'VLN_FIXES={" ".join(V2_FIXES)}' in r.stdout and "CODES_FROM_VERDICTS=1" in r.stdout and "route_final" not in r.stdout


def test_v1_unchanged_and_unknown_config_refused(tmp_path):
    suite = tmp_path / "suite.yaml"
    suite.write_text(SECRET)
    r, _ = _run(tmp_path, suite, DRY_RUN=1, CONFIG="v9")
    assert r.returncode == 2 and "unknown CONFIG" in r.stdout
    if not _tracked_clean():
        return
    r, run = _run(tmp_path, suite, DRY_RUN=1)
    fr = json.loads((run / "frozen.json").read_text())
    assert "vln_fixes" not in fr and "codes_from_verdicts" not in fr and "config" not in fr      # v1 frozen.json byte-for-byte keys
    assert "VLN_FIXES" not in r.stdout and "CODES_FROM_VERDICTS" not in r.stdout


def test_v2_full_flow_passes_flags_and_brief_checks_them(tmp_path):
    if not _tracked_clean():
        import pytest
        pytest.skip("tracked files modified: the launcher refuses by design")
    suite = tmp_path / "suite.yaml"
    suite.write_text(SECRET)
    r, run = _run(tmp_path, suite, VLN_EVAL=_fake_eval_v2(tmp_path), CONFIG="v2")
    assert r.returncode == 0, r.stdout + r.stderr
    env = (tmp_path / "env.txt").read_text().splitlines()
    assert "CODES_FROM_VERDICTS=1" in env and f"VLN_FIXES={' '.join(V2_FIXES)}" in env
    brief = (run / "brief.txt").read_text()
    assert "vln_fixes " + ",".join(V2_FIXES) in brief and "codes_from_verdicts True" in brief and "route_final False" in brief
    assert "config check: OK" in brief
    for text in (brief, (run / "launcher.log").read_text(), r.stdout):
        assert SECRET not in text


def test_brief_flags_a_run_whose_eval_did_not_use_the_frozen_flags(tmp_path):
    run = tmp_path / "eval"
    run.mkdir()
    (run / "meta.json").write_text(json.dumps({"vln_fixes": "stop_goal", "codes_from_verdicts": False}))
    fr = {"config": "v2", "vln_fixes": V2_FIXES, "route_final": False, "codes_from_verdicts": True}
    t = B.text(B.brief(run, fr))
    assert "config check: MISMATCH" in t and "vln_fixes" in t.split("config check:")[1]
    (run / "meta.json").write_text(json.dumps({"vln_fixes": " ".join(V2_FIXES), "codes_from_verdicts": True}))
    assert "config check: OK" in B.text(B.brief(run, fr))
    assert "config check" not in B.text(B.brief(run, {"model": "gurdy-sft-400"}))          # v1 brief unchanged
