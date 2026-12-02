"""brain/eval/vln_blind_offline.py: a BLIND VLN suite through the offline planner path (user, 2026-12-02: blind v3 offline, each model
once, alone and with the keyword fallback, plus the blind-v2 config). Full records go to the run dir (for the user); the brief has
totals + codes only: no episode id, instruction, reply or plan. A copy of the DEV episodes file stands in for a blind suite here."""
import json
import shutil
from pathlib import Path

import pytest

from brain.eval import vln_blind_offline as B
from brain.eval import vln_offline_suite as S
from brain.vln import gazebo_eval as G

ROOT = Path(__file__).resolve().parents[2]
DEV = ROOT / "brain/eval/vln_episodes_dev.yaml"


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    d = tmp_path_factory.mktemp("blindrun")
    suite = d / "fake_blind_suite.yaml"
    shutil.copy(DEV, suite)
    cfg = {"kw_a": {"model": None, "fallback": True, "fixes": ["stop_goal"]}, "kw_b": {"model": None, "fallback": False, "fixes": []}}
    out = d / "run"
    rc = B.main([str(suite), "--run-dir", str(out), "--config", "kw_a", "--config", "kw_b"], configs=cfg)
    return rc, out, G.load_suite(suite)


def test_configs_match_the_users_request():
    c = B.CONFIGS
    assert set(c) == {"sft400_alone", "sft400_fallback", "vlnv1_alone", "vlnv1_fallback", "blindv2_config",
                      "vlnv2_alone", "vlnv2_fallback"}   # v2 added 2026-12-02 (same request, the second fine-tune)
    assert c["vlnv1_alone"]["model"] == "gurdy-vln-v1" and c["vlnv1_alone"]["fallback"] is False
    assert c["sft400_fallback"]["model"] == "gurdy-sft-400" and c["sft400_fallback"]["fallback"] is True
    assert c["vlnv1_fallback"]["fixes"] == c["sft400_alone"]["fixes"] == list(B.FIXES_1_11)   # same code for both models
    v2 = c["blindv2_config"]                                                                   # = scripts/vln_blind_run.sh CONFIG=v2
    assert v2 == {"model": "gurdy-sft-400", "fallback": True, "fixes": ["stop_goal", "vocab_phrases", "via_first", "strict_handoff",
                                                                         "avoid_by_code"]}
    assert "route_final" not in B.FIXES_1_11


def test_full_records_go_to_the_run_dir_and_the_brief_has_codes_only(run):
    rc, out, suite = run
    assert rc == 0
    for n in ("kw_a", "kw_b"):
        assert json.loads((out / f"{n}.json").read_text())["records"]          # the user's full report
    brief = (out / "brief.txt").read_text() + (out / "brief.json").read_text()
    for ep in suite["episodes"]:
        assert ep["id"] not in brief and ep["text"] not in brief
    b = json.loads((out / "brief.json").read_text())
    assert set(b["configs"]) == {"kw_a", "kw_b"} and b["suite_sha256"]
    t = b["configs"]["kw_a"]
    assert set(t) >= {"overall", "nav", "answers", "false_claims", "avoid_violation_rate", "answer_codes", "failure_codes",
                      "plans_by_source", "llm_calls", "model_errors"}
    assert sum(t["plans_by_source"].values()) == len(suite["episodes"])


def test_stdout_is_the_brief_only(tmp_path, capsys):
    suite = tmp_path / "x_blind.yaml"
    shutil.copy(DEV, suite)
    B.main([str(suite), "--run-dir", str(tmp_path / "r"), "--config", "kw"], configs={"kw": {"model": None, "fallback": True, "fixes": []}})
    s = G.load_suite(suite)
    printed = capsys.readouterr()
    for ep in s["episodes"]:
        assert ep["text"] not in printed.out + printed.err and ep["id"] not in printed.out + printed.err


def test_refuses_an_existing_run_dir(tmp_path):
    (tmp_path / "r").mkdir()
    with pytest.raises(SystemExit):
        B.main([str(DEV), "--run-dir", str(tmp_path / "r"), "--config", "sft400_alone"])


def test_public_runner_still_refuses_blind_paths(tmp_path):
    with pytest.raises(SystemExit):
        S.run(tmp_path / "vln_blind_x.yaml")


def test_fallback_flag_reaches_the_planner(monkeypatch):
    seen = {}

    class P:
        def __init__(self, *a, **kw):
            seen.update(kw)
            raise RuntimeError("stop here")

    monkeypatch.setattr(S, "VLNPlanner", P)
    with pytest.raises(RuntimeError):
        S.run(DEV, model="m", fallback=False)
    assert seen == {"model": "m", "fallback": False}


def test_v2_configs_and_eval_driver_version():
    from pathlib import Path
    from brain.eval import vln_blind_offline as B
    from brain.eval.agents import AGENTS
    assert B.CONFIGS["vlnv2_alone"] == {"model": "gurdy-vln-v2", "fallback": False, "fixes": list(B.FIXES_1_11)}
    assert B.CONFIGS["vlnv2_fallback"]["fallback"] is True and "gurdy-vln-v2" in AGENTS
    t = (Path(__file__).resolve().parents[2] / "scripts/vln_sft_eval_1202.sh").read_text()
    assert "VERSION=${VERSION:-v1}; NAME=vln_sft_$VERSION; MODEL_NAME=gurdy-vln-$VERSION" in t
    assert "--config ${BC}_alone --config ${BC}_fallback" in t and "warm_vln gurdy-vln-v1" not in t
