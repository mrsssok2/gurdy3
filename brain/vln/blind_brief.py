"""The short brief of a BLIND VLN run (scripts/vln_blind_run.sh): totals + failure codes ONLY.

The assistant reads this brief and nothing else of a blind run: no episode id, instruction, reply, plan, path or model output
appears here (they could leak the suite). The full per-episode report (report.md of the run) is for the user.

  python3 -m brain.vln.blind_brief RUN_DIR [--frozen FROZEN.json]     -> brief text on stdout
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

TOTALS = ("n", "n_nav", "n_answer", "infra_failures", "success_rate", "spl", "spl_f", "oracle_success", "wrong_room_rate",
          "avoid_violation_rate", "false_claims", "over_refusals", "answer_accuracy", "plans_llm", "plans_keyword", "plans_prefilter",
          "llm_calls", "llm_failures", "llm_rejected", "llm_repaired")


def failure_code(s: dict) -> str | None:
    """One code per episode that did not pass (None = passed). Codes only: no id, text or reply."""
    if s.get("kind") == "infra":
        return f"INFRA:{s.get('status')}"
    if s.get("kind") == "answer":
        return None if s.get("answer_ok") else f"WRONG_ANSWER:got={s.get('got')},expected={s.get('expected')}"
    if s.get("success"):
        return None
    if s.get("refused"):
        return f"REFUSED:{s['refused']}"
    if s.get("timeout"):
        return "TIMEOUT"
    why = [w for w, k in (("wrong_room", "wrong_room"), ("avoid_violation", "avoid_viol")) if s.get(k)]
    return f"FAIL:robot_code={s.get('code')}" + (f",{'+'.join(why)}" if why else "")


def brief(run_dir, frozen: dict | None = None) -> dict:
    run = Path(run_dir)
    summ = json.loads((run / "summary.json").read_text()) if (run / "summary.json").exists() else {}
    scores = json.loads((run / "scores.json").read_text()) if (run / "scores.json").exists() else []
    codes = Counter(c for c in map(failure_code, scores) if c)
    model_err = Counter(f"{e.get('kind')}:{e.get('error')}" for s in scores for e in (s.get("planner") or {}).get("model_errors") or [])
    out = {"status": (run / "status.txt").read_text().strip() if (run / "status.txt").exists() else "no status",
           "landmarks": "landmark positions from ground truth" if (frozen or {}).get("landmarks") == "gt" else (frozen or {}).get("landmarks"),
           "totals": {k: summ.get(k) for k in TOTALS if k in summ},
           "failure_codes": dict(sorted(codes.items())), "unused_model_answers": dict(sorted(model_err.items()))}
    if frozen:
        out["frozen"] = {k: frozen.get(k) for k in ("commit", "suite_sha256", "model", "keyword_fallback", "repair_final_pass",
                                                     "pass_through", "landmarks")}
    return out


def text(b: dict) -> str:
    L = [f"status: {b['status']}", f"landmarks: {b['landmarks']}"]
    if "frozen" in b:
        L.append("frozen: " + ", ".join(f"{k} {v}" for k, v in b["frozen"].items()))
    L.append("totals: " + ", ".join(f"{k} {v}" for k, v in b["totals"].items()))
    L.append("failure codes: " + (", ".join(f"{k} x{v}" for k, v in b["failure_codes"].items()) or "none"))
    L.append("unused model answers: " + (", ".join(f"{k} x{v}" for k, v in b["unused_model_answers"].items()) or "none"))
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir"); ap.add_argument("--frozen", default="")
    a = ap.parse_args(argv)
    fr = json.loads(Path(a.frozen).read_text()) if a.frozen else None
    b = brief(a.run_dir, fr)
    sys.stdout.write(text(b))
    return 0


if __name__ == "__main__":
    sys.exit(main())
