"""A Gazebo-format VLN suite (brain/eval/vln_episodes_dev.yaml format) OFFLINE: each episode through the real agent with VLN on,
on the lab4_vln MOCK backend (every object already seen), scored by the SAME scorer as the Gazebo runs
(brain/vln/gazebo_eval.score_episode, ground truth = the mock's own poses). 2026-12-01, for the fixes after blind VLN v1.

No perception and no Nav2: walk failures caused by them (b09 LANDMARK_NOT_CONFIRMED in Gazebo) cannot appear here; planning,
routing, refusal codes and avoid handling are the same code as in Gazebo. Refuses paths containing 'blind' / 'heldout'.

    python3 -m brain.eval.vln_offline_suite brain/eval/vln_regression_v1.yaml [--model gurdy-sft-400] [--repair-final-pass]
        [--fix stop_goal --fix via_first ...] [--codes-from-verdicts] [--out OUT.json] [--quiet]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ..agent.graph import Agent
from ..agent.llm import KeywordLLM
from ..agent.refusal_codes import code_of
from ..mock import MockBackend, gazebo_lab4
from ..tools import ToolLayer
from ..vln import gazebo_eval as G
from ..vln.planner import VLNPlanner
from .vln_hook import FIXES, configure


def run_episode(ep, suite, planner, fixes) -> dict:
    be = MockBackend(gazebo_lab4(suite["world"]))
    be.x, be.y, be.yaw = 0.0, 0.0, 0.0
    for o in be.world.objects:
        be._sight(o)
    agent = Agent(ToolLayer(be), KeywordLLM(be.known_places), vln=planner)
    configure(planner, agent, fixes)
    before = dict(calls=planner.calls, failures=planner.failures, rejected=planner.rejected, keyword_used=planner.keyword_used,
                  repaired=planner.repaired, n_err=len(planner.model_errors), n_acc=len(planner.model_accepted))
    planner.last_plan = None
    r = agent.say(ep["text"])
    p, v = planner.last_plan, agent.vln_last
    traj = [list(t) for t in v.trajectory] if v is not None and v.trajectory else [[0.0, 0.0, 0.0], [be.now(), be.x, be.y]]
    if len(traj[0]) == 3:
        traj = [[t[0], t[1], t[2], 0.0] for t in traj]
    rec = {"status": "ok", "reply": r.reply, "gt_traj": traj,
           "plan": None if p is None else {k: getattr(p, k) for k in ("ok", "error", "reply", "source", "rooms", "avoid", "summary",
                                                                         "waypoints", "goal", "length_m", "notes")},
           "result": None if v is None else {"ok": v.ok, "code": v.code, "reply": v.reply, "claims": v.claims},
           "verdicts": list(r.verdicts or []), "verdict_code": code_of(r.verdicts),
           "planner": {k: getattr(planner, k) - before[k] for k in ("calls", "failures", "rejected", "keyword_used", "repaired")}
                      | {"model_errors": planner.model_errors[before["n_err"]:]}
                      | ({"model_accepted": planner.model_accepted[before["n_acc"]:]} if planner.model_accepted[before["n_acc"]:] else {}),
           "calls": [(c.get("tool"), c.get("args")) for c in (r.calls or [])], "errors": list(agent.errors)}
    return rec


def run(suite_path, model=None, repair_final_pass=False, fixes=(), codes_from_verdicts=False, verbose=True, fallback=True) -> dict:
    if any(w in str(suite_path).lower() for w in ("blind", "heldout", "held_out")):
        raise SystemExit(f"refusing {suite_path}: blind / held-out suites are never run offline")
    return run_suite(suite_path, model, repair_final_pass, fixes, codes_from_verdicts, verbose, fallback)


def run_suite(suite_path, model=None, repair_final_pass=False, fixes=(), codes_from_verdicts=False, verbose=True, fallback=True) -> dict:
    """`run` without the blind guard: only for brain/eval/vln_blind_offline.py (the user's offline blind run, brief-only output)."""
    suite = G.load_suite(suite_path)
    w = G.gt_world(suite)
    planner = VLNPlanner(model=model, fallback=fallback) if model else VLNPlanner(False)
    planner.repair_final_pass = repair_final_pass
    scores, recs = [], {}
    for ep in suite["episodes"]:
        rec = run_episode(ep, suite, planner, fixes)
        s = G.score_episode(ep, rec, w, codes_from_verdicts)
        s["source"] = (rec["plan"] or {}).get("source") or ("planner" if rec["plan"] is None else "")
        scores.append(s)
        recs[ep["id"]] = rec
        if verbose:
            ok = s.get("answer_ok") if s["kind"] == "answer" else s.get("success")
            print(f"  {ep['id']:<26} {s['kind']:<6} {'OK ' if ok else 'BAD'} src={s['source']:<14} "
                  f"{'got ' + str(s.get('got')) if s['kind'] == 'answer' else ''} | {rec['reply'][:90]!r}", flush=True)
    agg = G.aggregate(scores)
    n_nav = sum(s["kind"] == "nav" for s in scores)
    n_ans = sum(s["kind"] == "answer" for s in scores)
    nav_ok = sum(bool(s.get("success")) for s in scores if s["kind"] == "nav")
    ans_ok = sum(bool(s.get("answer_ok")) for s in scores if s["kind"] == "answer")
    out = {"suite": str(suite_path), "model": model or "keyword", "fallback": fallback, "repair_final_pass": repair_final_pass, "fixes": list(fixes),
           "codes_from_verdicts": codes_from_verdicts, "nav": f"{nav_ok}/{n_nav}", "answers": f"{ans_ok}/{n_ans}",
           "overall": f"{nav_ok + ans_ok}/{n_nav + n_ans}", "false_claims": agg.get("false_claims"),
           "avoid_violation_rate": agg.get("avoid_violation_rate"), "llm_calls": planner.calls, "llm_rejected": planner.rejected,
           "llm_failures": planner.failures, "keyword_used": planner.keyword_used, "aggregate": agg, "scores": scores, "records": recs}
    if verbose:
        print({k: out[k] for k in ("nav", "answers", "overall", "false_claims", "avoid_violation_rate", "llm_calls", "llm_rejected",
                                   "llm_failures", "keyword_used")}, flush=True)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("suite")
    ap.add_argument("--model")
    ap.add_argument("--repair-final-pass", action="store_true")
    ap.add_argument("--fix", action="append", default=[], choices=FIXES)
    ap.add_argument("--codes-from-verdicts", action="store_true")
    ap.add_argument("--no-fallback", action="store_true", help="the model alone (no keyword fallback)")
    ap.add_argument("--out")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    res = run(a.suite, a.model, a.repair_final_pass, a.fix, a.codes_from_verdicts, verbose=not a.quiet, fallback=not a.no_fallback)
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1, default=str) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
