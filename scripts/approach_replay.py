#!/usr/bin/env python3
"""Replay every committed fetch approach record through the OLD re-approach (one diagonal move per try) and the NEW split plan
(gurdy_core/re_approach.py, 2026-11-29): smallest x gap between the object and the rear-foot line during any sideways move, and
whether the object fell over (GT). Uses the logged object position before each re-approach move ('from') and the class zone.

    python3 scripts/approach_replay.py [DATA_DIR]
"""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gurdy_core"))
from gurdy_core import re_approach as RA  # noqa: E402
from gurdy_core.visual_servo import CLASS_INFO  # noqa: E402

_s = importlib.util.spec_from_file_location("alr", ROOT / "scripts/approach_lateral_report.py")
ALR = importlib.util.module_from_spec(_s)
_s.loader.exec_module(ALR)


def records(data):
    fell = {r["try"]: r for r in ALR.rows(data)}
    for f in sorted(data.glob("**/attempts_align.jsonl")):
        rec = next((json.loads(x) for x in f.read_text().splitlines() if '"approach": "done"' in x), None)
        if rec is None:
            continue
        tdir = f.parent.parent
        key = str(tdir.relative_to(data)).replace("/chat", "").replace("/raw", "")
        if "cube_gui" in key or key not in fell:
            continue
        r = fell[key]
        zone = CLASS_INFO[r["class"]][3] if r["class"] in CLASS_INFO else (-0.35, 0.0)
        old = new = float("inf")
        n_split = 0
        for m in rec.get("re_approach") or []:
            rel = m["from"]
            old = min(old, RA.sideways_gap(rel, [(rel[0] - zone[0], rel[1] - zone[1])]))
            p = RA.plan(rel, zone)
            n_split += len(p) > 1
            new = min(new, RA.sideways_gap(rel, p))
        yield {"try": key, "class": r["class"], "fell": r["fell"], "old_gap": old, "new_gap": new, "split": n_split,
               "n_moves": len(rec.get("re_approach") or [])}


def main():
    data = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs/results/data"
    rs = list(records(data))
    f = lambda v: "-" if v == float("inf") else f"{v:.3f}"           # noqa: E731
    print(f"{len(rs)} approaches; gap = smallest x distance object - rear-foot line during a sideways move (none = '-')\n")
    print("| try | class | re-approach moves | old gap (m) | new gap (m) | moves split | fell over (GT) |\n|---|---|---|---|---|---|---|")
    for r in sorted(rs, key=lambda r: (r["class"], r["old_gap"])):
        print(f"| {r['try']} | {r['class']} | {r['n_moves']} | {f(r['old_gap'])} | {f(r['new_gap'])} | {r['split']} | "
              f"{'-' if r['fell'] is None else ('YES' if r['fell'] else 'no')} |")
    fallen = [r for r in rs if r["fell"]]
    print(f"\nfell: {len(fallen)}; old gap of the fallen: {[f(r['old_gap']) for r in fallen]}; "
          f"smallest NEW gap anywhere: {f(min(r['new_gap'] for r in rs))}; approaches whose plan changes: {sum(1 for r in rs if r['split'])}")


if __name__ == "__main__":
    main()
