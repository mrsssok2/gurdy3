"""One REAL planning call through the VLN planner's own Ollama client, run inside the eval container before episode 1
(INC-20261130-02: in the 2026-11-30 DEV run both model calls timed out -- the warm-up had loaded the model with another
num_ctx, so the first call reloaded it for > 20 s under Gazebo load -- and the keyword fallback planned every episode while
the report said "model: gurdy-sft-400").

The planner runs with fallback OFF on the offline lab4 world (brain/eval/vln_dev.py), with the SAME client, timeout (20 s) and
num_ctx as in the episodes. Pass = the model answered (no transport failure / timeout); a rejected plan still exercised the
path and is reported, not failed. Exit 0 / 1; one JSON line on stdout.

  python3 -m brain.vln.preflight --model gurdy-sft-400 [--text "go to room D"] [--repair-final-pass]
"""
import argparse
import json
import sys

from ..eval import vln_dev as D
from .planner import VLNPlanner


def check(planner: VLNPlanner, text: str = "go to room D", world=None) -> dict:
    p = planner.plan(text, world or D.world())
    r = {"text": text, "calls": planner.calls, "failures": planner.failures, "rejected": planner.rejected,
         "latency_s": round(planner.latencies[-1], 3) if planner.latencies else None,
         "source": None if p is None else p.source, "ok": None if p is None else p.ok,
         "error": None if p is None else p.error, "raw": planner.last_raw}
    r["pass"] = planner.calls == 1 and planner.failures == 0
    return r


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--text", default="go to room D")
    ap.add_argument("--repair-final-pass", action="store_true")
    a = ap.parse_args(argv)
    pl = VLNPlanner(model=a.model, fallback=False)
    pl.repair_final_pass = a.repair_final_pass
    r = check(pl, a.text)
    r["model"] = a.model
    print(json.dumps(r), flush=True)
    return 0 if r["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
