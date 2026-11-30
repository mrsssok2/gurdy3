"""Offline replay of ONE VLN episode's planning call (LLM only, no Gazebo): the model's raw output and the validator's verdict.

The model input is the same as in the Gazebo run: the system prompt depends only on the room list (`world.rooms_text()`,
names from the suite's places file) and the user message only on the instruction; the client is the planner's own (temperature 0,
num_ctx = brain/fetch/picker.NUM_CTX, JSON schema). The validator runs on the GROUND-TRUTH world of the suite
(`gazebo_eval.gt_world`: doors + objects from GT, robot at the origin); in the Gazebo run doors came from /map and objects from the
GT-seeded semantic map, so a verdict that depends on exact door / object positions may differ. DEV suites only: never point this at
a blind / held-out suite.

  python3 -m brain.eval.vln_replay brain/eval/vln_episodes_dev.yaml dev_kitchen_avoid_office [--model gurdy-sft-400] [--n 3]
      [--repair-final-pass] [--out FILE.json]
"""
import argparse
import json
import sys
from pathlib import Path

from ..vln import gazebo_eval as G
from ..vln.plan import validate
from ..vln.planner import VLNPlanner, system_prompt, user_message


def replay(suite_path: str, episode: str, model: str, n: int = 3, repair_final_pass: bool = True, llm=None) -> dict:
    if any(w in suite_path.lower() for w in ("blind", "heldout", "held_out")):
        raise SystemExit("refusing: replay is for DEV suites only")
    s = G.load_suite(suite_path)
    ep = next(e for e in s["episodes"] if e["id"] == episode)
    world = G.gt_world(s)
    pl = VLNPlanner(llm, model=model, fallback=False) if llm is not None else VLNPlanner(model=model, fallback=False)
    pl.repair_final_pass = repair_final_pass
    tries = []
    for _ in range(n):
        pl.model_errors = []
        p = pl.plan(ep["text"], world)
        raw = pl.last_raw_model or pl.last_raw
        v = None
        if raw is not None:
            try:
                q = validate(raw, ep["text"], world, repair_final_pass=repair_final_pass)
                v = {"ok": q.ok, "error": q.error, "notes": list(q.notes), "answered": q.answered, "repaired": q.repaired}
            except Exception as e:                      # noqa: BLE001
                v = {"ok": False, "error": f"validator raised {type(e).__name__}: {e}"}
        tries.append({"raw": raw, "used": p is not None and p.source == "llm", "verdict": v, "model_errors": pl.model_errors,
                      "latency_s": round(pl.latencies[-1], 3) if pl.latencies else None})
    return {"suite": suite_path, "episode": episode, "text": ep["text"], "expect": ep.get("expect"), "model": model,
            "repair_final_pass": repair_final_pass, "rooms_text": world.rooms_text(),
            "system_prompt_chars": len(system_prompt(world)), "user_message": user_message(ep["text"]), "tries": tries,
            "identical_outputs": len({t["raw"] for t in tries}) == 1}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("suite"); ap.add_argument("episode")
    ap.add_argument("--model", default="gurdy-sft-400"); ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--repair-final-pass", action="store_true"); ap.add_argument("--out", default="")
    a = ap.parse_args(argv)
    r = replay(a.suite, a.episode, a.model, a.n, a.repair_final_pass)
    txt = json.dumps(r, indent=1)
    if a.out:
        Path(a.out).write_text(txt + "\n")
    print(txt)
    return 0


if __name__ == "__main__":
    sys.exit(main())
