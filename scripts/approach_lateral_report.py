#!/usr/bin/env python3
"""Fetch approaches in the committed logs: where the object sat relative to the robot after the back-up, how far the re-approach
walked SIDEWAYS, and whether the object fell (GT z of a lying object = half its smallest horizontal size; tries.jsonl / result.json
'can_after'). Geometry of the rear feet from robot.yaml (nominal stance). 2026-11-29, INC-20261129-04 (proposal only, nothing changed).

    python3 scripts/approach_lateral_report.py [DATA_DIR]      (default docs/results/data)
"""
import json
import math
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
R = yaml.safe_load((ROOT / "ros2_ws/src/gurdy_description/config/robot.yaml").read_text())
REAR = R["legs"]["mounts"]["rear"]
REACH = R["nominal_stance"]["foot_reach"]
FOOT_R = R["legs"]["foot"]["radius"]
REAR_FOOT = (REAR["xy"][0] + REACH * math.cos(REAR["yaw"]), REAR["xy"][1] + REACH * math.sin(REAR["yaw"]))   # left; right = -y
GT = {o["model"]: o for o in json.loads((ROOT / "docs/results/data/lab4_fetch/lab4_fetch_gt.json").read_text())["objects"] if o.get("model")}


def fell(model, after):
    """True if the GT pose after the try is a LYING pose of this object (z ~ half the smallest horizontal size), None if unknown."""
    o = GT.get(model)
    if not o or not after:
        return None
    z = float(after.split()[2])
    lying = min(o["size"][:2]) / 2
    return abs(z - lying) < 0.006 and z > 0.008


def rows(data):
    for f in sorted(data.glob("**/attempts_align.jsonl")):
        tdir = f.parent.parent                                 # .../<try>/chat/attempts_align.jsonl or .../raw/chat/...
        rec = next((json.loads(x) for x in f.read_text().splitlines() if '"approach": "done"' in x), None)
        if rec is None:
            continue
        tid = tdir.name if tdir.name != "raw" else tdir.parent.name
        tries = tdir.parent / "tries.jsonl"
        t = None
        if tries.exists():
            t = next((json.loads(x) for x in tries.read_text().splitlines() if f'"id": "{tid}"' in x), None)
        elif (tdir.parent / "result.json").exists():
            r = json.loads((tdir.parent / "result.json").read_text())
            t = {"model": "f_blue_can" if "can" in r["command"] else None, "can_after": " ".join(map(str, r.get("object_after") or []))}
        ra = rec.get("re_approach") or []
        lat = max((abs(m["from"][1] - m["to"][1]) for m in ra), default=0.0)
        ob = rec.get("obj_base") or [None, None]
        cls = GT.get((t or {}).get("model"), {}).get("class", "?")
        # closest a rear foot comes to the object's final grasp-zone position while the body moves sideways by `lat`
        dx = abs(ob[0] - REAR_FOOT[0]) if ob[0] is not None else None
        dy = max(0.0, REAR_FOOT[1] - lat) if ra else REAR_FOOT[1]
        yield {"try": str(tdir.relative_to(data)).replace("/chat", "").replace("/raw", ""), "class": cls, "obj_x": ob[0],
               "lateral": round(lat, 3), "foot_dx": None if dx is None else round(dx, 3), "foot_dy_min": round(dy, 3),
               "fell": fell((t or {}).get("model"), (t or {}).get("can_after"))}


def main():
    data = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs/results/data"
    rs = [r for r in rows(data) if "cube_gui" not in r["try"]]
    print(f"rear foot (nominal stance) at x {REAR_FOOT[0]:.3f}, y +-{REAR_FOOT[1]:.3f} m (foot radius {FOOT_R}); {len(rs)} approaches\n")
    print("| try | class | object x after back-up (m) | sideways re-approach (m) | object x - rear foot x (m) | rear foot y at the end of the sideways move (m) | fell over (GT) |")
    print("|---|---|---|---|---|---|---|")
    for r in sorted(rs, key=lambda r: (r["class"], -r["lateral"])):
        print(f"| {r['try']} | {r['class']} | {r['obj_x']} | {r['lateral']} | {r['foot_dx']} | {r['foot_dy_min']} | "
              f"{'-' if r['fell'] is None else ('YES' if r['fell'] else 'no')} |")


if __name__ == "__main__":
    main()
