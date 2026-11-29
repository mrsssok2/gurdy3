#!/usr/bin/env python3
"""Replay fetch sighting logs through SemanticMap (node settings) and compare the OLD exact colour match with the tolerant
gurdy_core.vision.color_match rule (2026-11-29, INC-20261129-05: orange mini cones confirmed as BROWN tracks were never matched).

Every STEP_S sim seconds of every log, for EVERY class x colour name ("pick up the <colour> <class>"), the confirmed tracks the
rule returns are graded against lab4_fetch ground truth (+ the try's teleported target): RIGHT = a GT object of that class AND
colour within GATE_M, WRONG = anything else (another object, a phantom, a colour that is not in the world). CPU only.

    python3 vision/replay_color_match.py RUN_DIR [RUN_DIR ...]     (RUN_DIRs as for vision/replay_fetch_sightings.py)
"""
import importlib.util
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gurdy_core"))
from gurdy_core.vision.color_match import best_color_matches  # noqa: E402
from gurdy_core.vision.colors import NAMES  # noqa: E402
from gurdy_core.vision.semantic_map import SemanticMap  # noqa: E402

_spec = importlib.util.spec_from_file_location("rfs", ROOT / "vision/replay_fetch_sightings.py")
RFS = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(RFS)
STEP_S, GATE_M = 10.0, 0.5
NODE = dict(RFS.NODE, ttl=60.0)                    # detector_node defaults (ttl 60 s since 2026-11-29)


def old_rule(colour, tracks):
    return [t for t in tracks if t.color == colour]


def new_rule(colour, tracks):
    return best_color_matches(colour, tracks, lambda t: t.color, lambda t: t.colors, lambda t: t.cls)


def grade(tracks, cls, colour, objs):
    right = wrong = 0
    for t in tracks:
        x, y = float(t.xyz[0]), float(t.xyz[1])
        if any(o["class"] == cls and (o.get("color") or "") == colour and math.hypot(o["x"] - x, o["y"] - y) <= GATE_M for o in objs):
            right += 1
        else:
            wrong += 1
    return right, wrong


def replay(paths):
    """-> per log: {"key", "old": [right, wrong], "new": [...], "target_first_s": {"old": t|None, "new": t|None}}"""
    out = []
    for p in paths:
        for run, t, log in RFS.runs([p]):
            objs = RFS.ground_truth(t)
            tgt = next((o for o in objs if o.get("target")), None) or next(o for o in objs if o["model"] == t["model"])
            pp = Path(p)
            base = pp.name if pp.parent.name == "data" else f"{pp.parent.name}/{pp.name}"     # smoke_1128b/can_1: unique keys
            key = f"{base}/{t['id']}" if (pp / "fetch").exists() else base
            m = SemanticMap(**NODE)
            res = {"key": key, "old": [0, 0], "new": [0, 0], "target_first_s": {"old": None, "new": None}}
            nxt = 0.0
            for i, s in enumerate(log):
                m.update(s["cls"], s["p"], s["score"], s["t"], range_m=s["range"], color=s.get("color", ""),
                         weight_scale=RFS.TRUNC_W if s.get("truncated") else 1.0)
                if s["t"] < nxt and i < len(log) - 1:
                    continue
                nxt = s["t"] + STEP_S
                conf = m.confirmed()
                classes = {tr.cls for tr in conf}
                for cls in classes:
                    tracks = [tr for tr in conf if tr.cls == cls]
                    for colour in NAMES:
                        for name, rule in (("old", old_rule), ("new", new_rule)):
                            r, w = grade(rule(colour, tracks), cls, colour, objs)
                            res[name][0] += r
                            res[name][1] += w
                for name, rule in (("old", old_rule), ("new", new_rule)):     # the try's own command
                    if res["target_first_s"][name] is None:
                        hit = [tr for tr in rule(tgt.get("color") or "", [tr for tr in conf if tr.cls == tgt["class"]])
                               if math.hypot(tgt["x"] - tr.xyz[0], tgt["y"] - tr.xyz[1]) <= GATE_M]
                        if hit:
                            res["target_first_s"][name] = round(s["t"], 1)
            out.append(res)
    return out


def main():
    rows = replay(sys.argv[1:])
    tot = {k: [sum(r[k][0] for r in rows), sum(r[k][1] for r in rows)] for k in ("old", "new")}
    print(f"{len(rows)} logs; every {STEP_S:.0f} s sim, every class x {len(NAMES)} colours")
    print(f"| rule | right matches | WRONG matches | logs whose own target is matched |\n|---|---|---|---|")
    for k in ("old", "new"):
        n = sum(1 for r in rows if r["target_first_s"][k] is not None)
        print(f"| {k} | {tot[k][0]} | {tot[k][1]} | {n}/{len(rows)} |")
    for r in rows:
        a, b = r["target_first_s"]["old"], r["target_first_s"]["new"]
        if a != b or r["old"][1] != r["new"][1]:
            print(f"  {r['key']}: own target first matched old {a} s -> new {b} s; wrong matches {r['old'][1]} -> {r['new'][1]}")


if __name__ == "__main__":
    main()
