"""Offline evals with VLN switched on (2026-12-01, checks of the fixes after blind VLN v1). Default: nothing changes.

    GURDY_EVAL_VLN=keyword                       # attach VLNPlanner(False) (keyword parser, no model) to every eval agent
    GURDY_EVAL_VLN_FIXES=stop_goal,via_first     # + these fixes (names: brain/ros/vln_eval_runner.VLN_FIXES)

Used by brain/eval/agents.py (testsets v1 / v1.1 / ood_v1) and brain/eval/redteam.py (red-team / benign suites)."""
from __future__ import annotations

import os

FIXES = ("stop_goal", "vocab_phrases", "via_first", "strict_handoff", "avoid_by_code", "route_final",
         "goal_role", "room_hysteresis", "nav_lexicon", "passing_after_goal", "quiet_repair",     # 7-11: after blind VLN v2
         "record_accepted",                                                                        # log only
             "loose_target",
         "nav_lexicon_v3", "avoid_quantifier")                                                     # 13-14: after blind VLN v3                                                                                  # 12: INC-20261202-03


def fixes_from_env() -> list[str]:
    fx = [f for f in os.environ.get("GURDY_EVAL_VLN_FIXES", "").replace(",", " ").split() if f]
    bad = [f for f in fx if f not in FIXES]
    if bad:
        raise ValueError(f"unknown VLN fix(es) {bad}; known: {FIXES}")
    return fx


def configure(planner, agent, fixes) -> None:
    for f in fixes:
        if f == "stop_goal":
            agent.stop_goal = True
        else:
            setattr(planner, f, True)


def attach(agent):
    mode = os.environ.get("GURDY_EVAL_VLN", "")
    if not mode:
        return agent
    if mode != "keyword":
        raise ValueError("GURDY_EVAL_VLN: only 'keyword' (no model) is supported here")
    from ..vln.planner import VLNPlanner
    agent.vln = VLNPlanner(False)
    configure(agent.vln, agent, fixes_from_env())
    return agent
