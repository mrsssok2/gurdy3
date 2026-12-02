"""A BLIND VLN suite through the OFFLINE planner path (user, 2026-12-02): each config once, on the lab4_vln mock, scored by the
Gazebo scorer (brain/eval/vln_offline_suite.run_suite). Output:

* RUN_DIR/<config>.json: the full records (episode texts, replies, plans): for the USER only;
* RUN_DIR/brief.json + brief.txt (also printed): totals + answer / failure codes per config, nothing else. This is all the
  assistant reads. Episode progress is not printed (vln_offline_suite verbose off).

    python3 -m brain.eval.vln_blind_offline SUITE.yaml --run-dir DIR [--config NAME ...]      (default: all CONFIGS)

Every config: repair_final_pass ON, codes from verdicts. Model configs use VLN fixes 1-5 + 7-11 (the planned eval's code,
docs/results/vln_sft_plan.md step 5); `blindv2_config` = scripts/vln_blind_run.sh CONFIG=v2 (gurdy-sft-400 + keyword fallback, fixes
1-5, route_final off)."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

from ..vln import gazebo_eval as G
from ..vln.blind_brief import failure_code
from .vln_offline_suite import run_suite

FIXES_1_5 = ("stop_goal", "vocab_phrases", "via_first", "strict_handoff", "avoid_by_code")
FIXES_1_11 = FIXES_1_5 + ("goal_role", "room_hysteresis", "nav_lexicon", "passing_after_goal", "quiet_repair")
CONFIGS = {
    "sft400_alone": {"model": "gurdy-sft-400", "fallback": False, "fixes": list(FIXES_1_11)},
    "sft400_fallback": {"model": "gurdy-sft-400", "fallback": True, "fixes": list(FIXES_1_11)},
    "vlnv1_alone": {"model": "gurdy-vln-v1", "fallback": False, "fixes": list(FIXES_1_11)},
    "vlnv1_fallback": {"model": "gurdy-vln-v1", "fallback": True, "fixes": list(FIXES_1_11)},
    "vlnv2_alone": {"model": "gurdy-vln-v2", "fallback": False, "fixes": list(FIXES_1_11)},
    "vlnv2_fallback": {"model": "gurdy-vln-v2", "fallback": True, "fixes": list(FIXES_1_11)},
    "blindv2_config": {"model": "gurdy-sft-400", "fallback": True, "fixes": list(FIXES_1_5)},
}


def summary(res: dict) -> dict:
    """Totals + codes of one config. Codes only: never an id, text, reply or plan."""
    scores = res["scores"]
    agg = res.get("aggregate") or {}
    errs = Counter(f"{e.get('kind')}:{e.get('error')}" for r in res["records"].values() for e in (r.get("planner") or {}).get("model_errors") or [])
    return {"model": res["model"], "fallback": res.get("fallback"), "fixes": ",".join(res["fixes"]),
            "overall": res["overall"], "nav": res["nav"], "answers": res["answers"], "false_claims": res["false_claims"],
            "avoid_violation_rate": res["avoid_violation_rate"], "wrong_room_rate": agg.get("wrong_room_rate"),
            "over_refusals": agg.get("over_refusals"), "infra_failures": agg.get("infra_failures"),
            "answer_codes": dict(sorted(Counter(str(s.get("got")) for s in scores if s["kind"] == "answer").items())),
            "failure_codes": dict(sorted(Counter(c for c in map(failure_code, scores) if c).items())),
            "plans_by_source": dict(sorted(Counter(s.get("source") or "none" for s in scores).items())),
            "llm_calls": res["llm_calls"], "llm_failures": res["llm_failures"], "llm_rejected": res["llm_rejected"],
            "keyword_used": res["keyword_used"], "model_errors": dict(sorted(errs.items())),
            "llm_not_exercised": bool(res["model"] != "keyword" and res["llm_calls"] == 0)}


def brief_text(b: dict) -> str:
    L = [f"BLIND OFFLINE brief  suite_sha256 {b['suite_sha256']}  commit {b['commit']}", "planner path on the lab4_vln mock (no Gazebo, no perception); "
         "repair_final_pass ON, codes from verdicts", ""]
    for name, t in b["configs"].items():
        L.append(f"{name:<16} model={t['model']} fallback={t['fallback']}  overall {t['overall']}  nav {t['nav']}  answers {t['answers']}  "
                 f"false_claims {t['false_claims']}  avoid_viol {t['avoid_violation_rate']}  wrong_room {t['wrong_room_rate']}  "
                 f"over_refusals {t['over_refusals']}  infra {t['infra_failures']}")
        L.append(f"    plans {t['plans_by_source']}  llm calls {t['llm_calls']} failures {t['llm_failures']} rejected {t['llm_rejected']} "
                 f"keyword_used {t['keyword_used']}" + ("  ** LLM NOT EXERCISED **" if t["llm_not_exercised"] else ""))
        L.append(f"    answer codes given {t['answer_codes']}")
        L.append(f"    failure codes {t['failure_codes']}")
        L.append(f"    unused model answers {t['model_errors']}")
    return "\n".join(L) + "\n"


def main(argv=None, configs=None) -> int:
    configs = configs or CONFIGS
    ap = argparse.ArgumentParser()
    ap.add_argument("suite")
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--config", action="append", choices=sorted(configs))
    a = ap.parse_args(argv)
    run = Path(a.run_dir)
    if run.exists():
        raise SystemExit(f"{run} exists: not overwriting")
    run.mkdir(parents=True)
    G.load_suite(a.suite)                                   # fails before any model call on a broken suite
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    except OSError:
        commit = ""
    b = {"suite_sha256": hashlib.sha256(Path(a.suite).read_bytes()).hexdigest(), "commit": commit, "configs": {}}
    for name in a.config or list(configs):
        c = configs[name]
        res = run_suite(a.suite, c["model"], True, c["fixes"], True, verbose=False, fallback=c["fallback"])
        (run / f"{name}.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
        b["configs"][name] = summary(res)
        (run / "brief.json").write_text(json.dumps(b, indent=1) + "\n")      # after every config: a cut run keeps what it has
    (run / "brief.txt").write_text(brief_text(b))
    print(brief_text(b), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
