"""INC-20261130-02: the 2026-11-30 VLN DEV Gazebo run with MODEL=gurdy-sft-400 was planned ENTIRELY by the keyword fallback (both
model calls timed out: the warm-up had loaded the model with num_ctx 4096, the planner's client asks 2048, so the first call
reloaded the model for > 20 s under Gazebo load) while the report said "model: gurdy-sft-400".
Fixes: warm-up with the client's own num_ctx; one real planning call inside the container before episode 1 (stop loudly);
plan source + model call counts per episode in the report; "LLM path not exercised" when the model planned nothing.
The client timeout (20 s) and the scoring are unchanged."""
import json
import os
import subprocess

import pytest

from brain.eval import vln_dev as D
from brain.fetch import picker as FP
from brain.ros.vln_eval_runner import planner_counts
from brain.tests.test_vln_gazebo import DEV, ROOT, _ep, _rec, _stub, _suite, _to_goal, cleanup_runs  # noqa: F401
from brain.vln import gazebo_eval as G
from brain.vln import preflight as PF
from brain.vln.planner import VLNPlanner

GOOD = json.dumps({"kind": "go", "steps": [{"action": "enter", "target": {"room": "room D"}}]})


# ---------------------------------------------------------------- warm-up num_ctx = the client's num_ctx

def test_vln_client_and_warm_up_use_the_same_context_size():
    body = VLNPlanner(model="gurdy-sft-400").llm.body("s", "u")
    assert body["options"]["num_ctx"] == FP.NUM_CTX == 2048
    assert FP.OllamaFetchLLM().body("s", "u")["options"]["num_ctx"] == FP.NUM_CTX
    lib = (ROOT / "scripts/lib_ollama.sh").read_text()
    assert lib.count('\\"options\\":{\\"num_ctx\\":$ctx}') == 2 and "local model=$1 ctx=${2:-4096}" in lib
    sh = (ROOT / "scripts/vln_eval.sh").read_text()
    assert "grep -oE '^NUM_CTX = [0-9]+' brain/fetch/picker.py" in sh and 'ollama_prepare "$MODEL" "$VLN_CTX"' in sh


def test_client_timeout_is_unchanged():
    assert VLNPlanner(model="gurdy-sft-400").llm.timeout == 20.0


# ---------------------------------------------------------------- preflight: one real planning call

def test_preflight_passes_when_the_model_answers():
    r = PF.check(VLNPlanner(lambda s, u: GOOD, fallback=False), "go to room D")
    assert r["pass"] and r["calls"] == 1 and r["failures"] == 0 and r["source"] == "llm" and r["ok"]


def test_preflight_fails_on_a_timeout_and_never_falls_back():
    def timeout(system, user):
        raise TimeoutError("timed out")
    pl = VLNPlanner(timeout, fallback=False)
    r = PF.check(pl, "go to room D")
    assert not r["pass"] and r["failures"] == 1 and r["source"] is None and pl.keyword_used == 0


def test_preflight_a_rejected_plan_still_exercised_the_model():
    r = PF.check(VLNPlanner(lambda s, u: '{"kind": "go", "steps": []}', fallback=False), "go to room D")
    assert r["pass"] and r["rejected"] == 1 and r["source"] is None


# ---------------------------------------------------------------- runner record + report

def test_runner_records_the_planner_counts():
    pl = VLNPlanner(lambda s, u: GOOD)
    pl.plan("go to room D", D.world())
    c = planner_counts(pl)
    assert c["model"] and c["calls"] == 1 and c["failures"] == 0 and c["keyword_used"] == 0 and len(c["latencies_s"]) == 1
    assert planner_counts(VLNPlanner(False))["model"] is False


def _scored(sources, meta_model):
    s = _suite()
    w = G.gt_world(s)
    eps = [_ep(0), _ep(0)]                         # the chair-barrel episode twice (only the plan source differs)
    scores = []
    for ep, src in zip(eps, sources):
        rec = _rec(ep, _to_goal(ep))
        rec["plan"]["source"] = src
        rec["planner"] = {"model": True, "calls": 1, "failures": 1 if src == "keyword" else 0, "rejected": 0, "keyword_used": int(src == "keyword"),
                          "repaired": 0, "latencies_s": [20.8 if src == "keyword" else 0.6]}
        scores.append(G.score_episode(ep, rec, w))
    agg = G.aggregate(scores)
    return agg, G.report_md("t", scores, agg, {"model": meta_model})


def test_report_flags_a_model_run_planned_only_by_the_keyword_parser():
    agg, md = _scored(["keyword", "keyword"], "gurdy-sft-400")
    assert agg["plans_llm"] == 0 and agg["plans_keyword"] == 2 and agg["llm_failures"] == 2
    assert md.startswith("# VLN Gazebo run") and "**LLM path not exercised**" in md and "NOT a result of the LLM planner" in md
    assert "| plans by the LLM / by the keyword parser | 0 / 2 |" in md and "keyword (1 / 1 / 0)" in md


def test_report_has_no_flag_when_the_model_planned():
    agg, md = _scored(["llm", "keyword"], "gurdy-sft-400")
    assert agg["plans_llm"] == 1 and "not exercised" not in md and "llm (1 / 0 / 0)" in md


def test_keyword_runs_are_not_flagged():
    agg, md = _scored(["keyword", "keyword"], "keyword")
    assert "not exercised" not in md


def test_scoring_itself_is_unchanged_by_the_plan_source():
    a1, _ = _scored(["keyword", "keyword"], "gurdy-sft-400")
    a2, _ = _scored(["llm", "llm"], "gurdy-sft-400")
    for k in ("success_rate", "spl", "spl_f", "oracle_success", "wrong_room_rate", "avoid_violation_rate", "false_claims"):
        assert a1[k] == a2[k]


# ---------------------------------------------------------------- the host script: preflight before episode 1

def _host_llm(tmp_path, preflight_ok: bool):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    pf = '{"pass": true, "calls": 1, "failures": 0}' if preflight_ok else '{"pass": false, "calls": 1, "failures": 1}'
    _stub(bindir, "docker", f'''echo "$@" >> "{tmp_path}/docker_calls.txt"
case "$1" in
  ps) ;; rm) exit 0 ;; image) exit 0 ;;
  run) echo ok ;;
  compose) case "$*" in *gurdy3_vln_preflight*) echo '{pf}'; exit {0 if preflight_ok else 1} ;; esac; exit 5 ;;
esac''')
    _stub(bindir, "curl", f'''echo "$@" >> "{tmp_path}/curl_calls.txt"
case "$*" in *api/tags*) echo '{{"models": [{{"name": "gurdy-sft-400:latest"}}]}}' ;; *) echo '{{}}' ;; esac''')
    run = ROOT / "brain/runs/vln_eval" / f"_selftest_{os.getpid()}_{tmp_path.name}"
    env = {k: v for k, v in os.environ.items() if not k.startswith("GPU_LOCK")}
    env.update({"PATH": f"{bindir}:{env['PATH']}", "GPU_LOCK": str(tmp_path / "lock"), "RUN_DIR": str(run), "ATTEMPTS": "1",
                "WALL_MIN": "5", "SKIP_BUILD": "1", "MODEL": "gurdy-sft-400", "REPAIR_FINAL_PASS": "1", "RETRY_SLEEP": "0",
                "ONLY": "dev_unknown_sofa"})
    r = subprocess.run(["bash", str(ROOT / "scripts/vln_eval.sh"), str(DEV)], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
    return r, run


def test_host_script_stops_loudly_when_the_preflight_fails(tmp_path, cleanup_runs):
    r, run = _host_llm(tmp_path, False)
    log = (run / "run.log").read_text()
    calls = (tmp_path / "docker_calls.txt").read_text()
    assert r.returncode != 0 and "LLM PREFLIGHT FAILED" in log, log + r.stderr
    assert "gurdy3_vln_eval" not in calls and not list((run / "episodes").glob("*.json"))       # no episode started
    assert (run / "status.txt").read_text().startswith("FAILED llm_preflight")


def test_host_script_warms_up_with_the_client_ctx_then_runs_after_a_passing_preflight(tmp_path, cleanup_runs):
    r, run = _host_llm(tmp_path, True)
    log = (run / "run.log").read_text()
    calls = (tmp_path / "docker_calls.txt").read_text()
    assert "LLM preflight OK" in log, log + r.stderr
    pre = [c for c in calls.splitlines() if "gurdy3_vln_preflight" in c][0]
    assert "RFP=--repair-final-pass" in pre and "MODEL=gurdy-sft-400" in pre
    assert calls.index("gurdy3_vln_preflight") < calls.index("gurdy3_vln_eval")                # before episode 1
    warm = [c for c in (tmp_path / "curl_calls.txt").read_text().splitlines() if "api/generate" in c]
    assert warm and all('"num_ctx":2048' in c for c in warm)


# ---------------------------------------------------------------- 2026-11-30 VLN rerun: an unused model answer is recorded
# (dev_kitchen_avoid_office: 1 model call, rejected -> keyword plan, but the run kept neither the model output nor the reason)

def test_a_rejected_model_answer_is_recorded_with_its_error_and_output():
    bad = '{"kind": "go", "steps": []}'
    pl = VLNPlanner(lambda s, u: bad)
    p = pl.plan("go to room D", D.world())
    assert p.source == "keyword" and pl.rejected == 1
    (e,) = planner_counts(pl)["model_errors"]
    assert e["kind"] == "rejected" and e["error"] and e["raw"] == bad


def test_a_failed_model_call_is_recorded():
    def timeout(system, user):
        raise TimeoutError("timed out")
    pl = VLNPlanner(timeout)
    pl.plan("go to room D", D.world())
    (e,) = planner_counts(pl)["model_errors"]
    assert e["kind"] == "failure" and "TimeoutError" in e["error"] and e["raw"] is None


def test_an_unknown_landmark_refusal_is_labelled_prefilter_not_keyword():
    pl = VLNPlanner(lambda s, u: GOOD)
    p = pl.plan("go past the sofa to room D", D.world())
    assert p is not None and p.error == "UNKNOWN_LANDMARK" and p.source == "prefilter" and pl.calls == 0 and pl.keyword_used == 0


def test_report_lists_unused_model_answers_and_prefilter_refusals():
    s = _suite()
    w = G.gt_world(s)
    ep = _ep(0)
    rec = _rec(ep, _to_goal(ep))
    rec["plan"]["source"] = "keyword"
    rec["planner"] = {"model": True, "calls": 1, "failures": 0, "rejected": 1, "keyword_used": 1, "repaired": 0, "latencies_s": [1.6],
                      "model_errors": [{"kind": "rejected", "error": "BAD_SCHEMA", "notes": ["steps: empty"], "raw": '{"kind": "go", "steps": []}'}]}
    sc = [G.score_episode(ep, rec, w)]
    agg = G.aggregate(sc)
    md = G.report_md("t", sc, agg, {"model": "gurdy-sft-400"})
    assert "Model answers that were not used" in md and "| rejected | BAD_SCHEMA | steps: empty |" in md and '"steps": []' in md
    assert agg["plans_prefilter"] == 0 and "| refused by the unknown-landmark pre-filter (no model call) | 0 |" in md


# ---------------------------------------------------------------- fetch summary heading names the run

def test_fetch_summary_heading_names_the_run():
    import importlib.util
    spec = importlib.util.spec_from_file_location("r1128", ROOT / "scripts/overnight_1128_report.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    from pathlib import Path
    assert m.run_title(Path("docs/results/data/overnight_1128")) == "Overnight 2026-11-28"
    assert m.run_title(Path("docs/results/data/retest_1130b")) == "Fetch run retest_1130b"
    spec2 = importlib.util.spec_from_file_location("r1129", ROOT / "scripts/overnight_1129_report.py")
    m2 = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(m2)
    md = "# t\n\n## b) Full fetch x1 (search ...), fresh stack per try\n\nbody\n\n## next\n"
    assert m2.section_after(md, "## b) Full fetch") == "body"
