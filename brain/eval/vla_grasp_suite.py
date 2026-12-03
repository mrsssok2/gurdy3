"""Loader + checker of the VLA held-out grasp suite (format: docs/vla_heldout_format.md).

The assistant never reads the suite: `python -m brain.eval.vla_grasp_suite SUITE.yaml` prints only "OK (N cases)" or one line per
problem, as "<case id>: <problem kind>" (never the case's values). Checks: top-level fields, unique ids, known fields only, object one
of the 8 lab4_fetch small objects, offset 2 numbers in [-0.05, 0.05] and not one of today's grasp-test offsets, yaw in [-180, 180],
object_xy on free floor of the lab4 map with >= 0.6 m to every wall / non-free cell and to every other lab4_fetch object.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
GT = ROOT / "docs/results/data/lab4_fetch/lab4_fetch_gt.json"
MAP = ROOT / "maps/lab4_map.yaml"
OBJECTS = {"red_cube", "blue_cube", "red_can", "blue_can", "orange_cone", "green_cone", "red_mini_extinguisher", "yellow_mini_toolbox"}
FIELDS = {"id", "object", "offset", "object_yaw_deg", "object_xy", "note"}
TOP = {"name", "author", "written", "cases"}
OFFSET_MAX = 0.05
TODAY_OFFSETS = [(0.03, 0.02), (-0.02, -0.03), (0.04, 0.00)]
CLEAR_M = 0.6


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _pair(v):
    return isinstance(v, (list, tuple)) and len(v) == 2 and all(_num(x) for x in v)


class FreeSpace:
    def __init__(self, yaml_path=MAP):
        import numpy as np
        from PIL import Image
        m = yaml.safe_load(Path(yaml_path).read_text())
        self.res, self.ox, self.oy = float(m["resolution"]), float(m["origin"][0]), float(m["origin"][1])
        self.img = np.array(Image.open(Path(yaml_path).parent / m["image"]))
        self.h, self.w = self.img.shape[:2]

    def clear(self, x, y, r):
        """All map cells within r of (x, y) are known-free (and inside the map)."""
        n = int(math.ceil(r / self.res))
        ci, cj = self.h - 1 - int((y - self.oy) / self.res), int((x - self.ox) / self.res)
        for di in range(-n, n + 1):
            for dj in range(-n, n + 1):
                if (di * di + dj * dj) * self.res ** 2 > r * r:
                    continue
                i, j = ci + di, cj + dj
                if not (0 <= i < self.h and 0 <= j < self.w) or self.img[i, j] <= 250:
                    return False
        return True


def check(path, free: FreeSpace | None = None) -> tuple[list[str], int]:
    """-> (error lines "<id>: <kind>", number of cases)."""
    try:
        doc = yaml.safe_load(Path(path).read_text())
    except Exception as e:  # noqa: BLE001
        return [f"(file): not valid YAML ({type(e).__name__})"], 0
    errs = []
    if not isinstance(doc, dict):
        return ["(file): top level is not a mapping"], 0
    for k in sorted(TOP - set(doc)):
        errs.append(f"(file): missing top-level field '{k}'")
    for k in sorted(set(doc) - TOP):
        errs.append(f"(file): unknown top-level field '{k}'")
    cases = doc.get("cases")
    if not isinstance(cases, list) or not cases:
        return errs + ["(file): 'cases' is not a non-empty list"], 0
    gt = {o["name"]: o for o in json.loads(GT.read_text())["objects"]}
    seen = set()
    for n, c in enumerate(cases, 1):
        if not isinstance(c, dict):
            errs.append(f"(case #{n}): not a mapping"); continue
        cid = c.get("id")
        label = str(cid) if isinstance(cid, (str, int)) and str(cid).strip() else f"(case #{n})"
        if label.startswith("(case"):
            errs.append(f"{label}: missing id")
        elif label in seen:
            errs.append(f"{label}: duplicate id")
        seen.add(label)
        for k in sorted(set(c) - FIELDS):
            errs.append(f"{label}: unknown field '{k}'")
        obj = c.get("object")
        if obj not in OBJECTS:
            errs.append(f"{label}: unknown object")
        off = c.get("offset")
        if not _pair(off):
            errs.append(f"{label}: offset missing or not 2 numbers")
        else:
            if any(abs(v) > OFFSET_MAX + 1e-9 for v in off):
                errs.append(f"{label}: offset out of range")
            if any(abs(off[0] - a) < 1e-9 and abs(off[1] - b) < 1e-9 for a, b in TODAY_OFFSETS):
                errs.append(f"{label}: offset is one of today's grasp-test offsets")
        if "object_yaw_deg" in c and not (_num(c["object_yaw_deg"]) and -180 <= c["object_yaw_deg"] <= 180):
            errs.append(f"{label}: object_yaw_deg not a number in -180..180")
        if "note" in c and not isinstance(c["note"], str):
            errs.append(f"{label}: note is not text")
        if "object_xy" in c:
            xy = c["object_xy"]
            if not _pair(xy):
                errs.append(f"{label}: object_xy not 2 numbers")
            else:
                free = free or FreeSpace()
                if not free.clear(xy[0], xy[1], CLEAR_M):
                    errs.append(f"{label}: object_xy not free (wall / unknown within 0.6 m)")
                near = [o for name, o in gt.items() if name != obj and math.hypot(o["x"] - xy[0], o["y"] - xy[1]) < CLEAR_M]
                if near:
                    errs.append(f"{label}: object_xy within 0.6 m of another object")
    return errs, len(cases)


def load(path) -> list[dict]:
    """Cases of a suite that passes check(); raises ValueError (error lines only) otherwise."""
    errs, _ = check(path)
    if errs:
        raise ValueError("\n".join(errs))
    return yaml.safe_load(Path(path).read_text())["cases"]


def main(argv=None):
    a = argv if argv is not None else sys.argv[1:]
    if len(a) != 1:
        print("usage: python -m brain.eval.vla_grasp_suite SUITE.yaml"); return 2
    errs, n = check(a[0])
    if errs:
        print("\n".join(errs)); return 1
    print(f"OK ({n} cases)"); return 0


if __name__ == "__main__":
    sys.exit(main())
