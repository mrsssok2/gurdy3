#!/usr/bin/env python3
"""VLA held-out grasp eval report (docs/results/vla_eval.md). Reads RUN/*/tries.jsonl (one dir per controller x run) and the inference
check verdict, applies the pre-registered rule (gurdy_core.vla_eval.verdict, docs/results/vla_plan.md) and writes:
  RUN/brief.txt   totals per controller + per run + the rule verdicts ONLY (the one file the assistant reads: no case ids / values)
  RUN/report.md   the full per-case table (for the user)
  RUN/result.json
    python3 scripts/vla_heldout_report.py RUN_DIR N_CASES [CHECK_VERDICT_JSON]"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gurdy_core"))
from gurdy_core import vla_eval as VE  # noqa: E402


def load_rows(run: Path):
    rows = []
    for f in sorted(run.glob("*/tries.jsonl")):
        rows += [json.loads(x) for x in f.read_text().splitlines() if x.strip()]
    return [r for r in rows if r.get("controller")]


def main(argv=None):
    a = list(argv if argv is not None else sys.argv[1:])
    info_only = "--info-only" in a
    a = [x for x in a if x != "--info-only"]
    run, n = Path(a[0]), int(a[1])
    check = json.loads(Path(a[2]).read_text()) if len(a) > 2 and Path(a[2]).exists() else None
    rows = load_rows(run)
    summ = VE.summarize(rows)
    runtime = None if check is None else bool(check.get("pass"))
    v = VE.verdict(summ, runtime, 2 * n)
    (run / "result.json").write_text(json.dumps({"summary": summ, "verdict": v, "n_cases": n}, indent=1) + "\n")
    lines = []
    if info_only:
        lines += ["INFO ONLY (user decision 2026-12-03): the rule-4 inference check FAILED (full inference p95 847 ms > 100 ms) and that",
                  "verdict stands; this run changes nothing in the adoption decision: the pipeline stays. The suite is spent after this run."]
        v["decision"] = "pipeline stays (rule 4 failed; this held-out run is information only)"
    lines.append(f"VLA held-out grasp eval: {n} cases x 2 runs per controller (expected {2 * n} tries each)")
    for c in ("pipeline", "vla"):
        s = summ.get(c)
        if not s:
            lines.append(f"{c}: no tries")
            continue
        per_run = ", ".join(f"run {k} {r['success']}/{r['tries']}" for k, r in sorted(s["runs"].items()))
        lines.append(f"{c}: success {s['success']}/{s['tries']} ({per_run}); knocked over {s['knocked']}, dropped {s['dropped']}, "
                     f"slipped {s['slipped']}, missed {s['missed']}, errors {s['error']}; false 'holding' claims: n/a (the grasp bench "
                     "makes no claims; the claim comes from the fetch hold check, rule 3)")
    for k, r in v["rules"].items():
        lines.append(f"rule {k}: {'PASS' if r['pass'] else ('FAIL' if r['pass'] is False else 'not run / not measured')} ({r['detail']})")
    lines.append(f"decision: {v['decision']}")
    (run / "brief.txt").write_text("\n".join(lines) + "\n")
    md = ["# VLA held-out grasp eval: full report (for the user)", "", "```", *lines, "```", "",
          "| controller | run | case | object | outcome | window s | top rise cm | knocked | bench outcome | detail |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: (r["controller"], str(r.get("run")), str(r.get("case")))):
        w = r.get("window") or {}
        md.append(f"| {r['controller']} | {r.get('run')} | {r.get('case')} | {r.get('object')} | {r.get('outcome')} | "
                  f"{w.get('best_window_s', '')} | {'' if w.get('top_rise') is None else round(100 * w['top_rise'], 1)} | "
                  f"{r.get('knocked')} | {r.get('outcome_bench')} | {(w.get('detail') or r.get('detail') or '')[:80]} |")
    (run / "report.md").write_text("\n".join(md) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
