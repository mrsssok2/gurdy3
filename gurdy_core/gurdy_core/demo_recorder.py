"""VLA demo recording (docs/results/vla_plan.md), pure parts: the episode plan (random grasp placements from TRAINING seeds only),
the per-episode writer (frames + steps.jsonl + meta.json) and the deadline rule. No ROS imports; used by scripts/grasp_test.py
(--record / --plan-seed / --deadline-utc, all default off) and scripts/vla_record_night.sh.

Episode dir: <root>/<NNNN>_<object>/
  wrist/<k>.jpg, body/<k>.jpg      RGB frames (320x240) at the record rate
  steps.jsonl                      one row per frame: t (sim s), q (5 arm joints), fingers (2), q_cmd (last commanded arm target),
                                   grip_cmd (last gripper effort command), wrist / body frame file (null if none yet)
  meta.json                        instruction, class, object, offset, object_yaw, seed, outcome (filled at the end), success
Only episodes with success == true (sim ground truth: lifted and held) are used as demos; all are kept for counting.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

SEED_MAX = 10000                     # training seeds are < 10000 (held-out placements never come from a seed)
OFFSET_MAX = 0.05                    # m, |dx|, |dy| from the class grasp-zone centre (= the held-out suite range)
HELDOUT_EXCLUDED = ((0.03, 0.02), (-0.02, -0.03), (0.04, 0.0))     # today's fixed grasp_test offsets: never in the demos
YAW_CLASSES = ("small_box", "mini_toolbox")                         # object yaw matters only for these
WORDS = {"small_box": "cube", "mini_toolbox": "toolbox", "can": "can", "mini_cone": "cone", "mini_extinguisher": "extinguisher"}


def episode_plan(seed: int, classes, instances: dict, tries_per_class: int) -> dict:
    """-> {(class, k): {object, offset, object_yaw}}; instances = {class: [object names]} (round-robin over them)."""
    if not 0 <= seed < SEED_MAX:
        raise ValueError(f"demo seeds must be in [0, {SEED_MAX}) (held-out placements are never seeded)")
    rng = random.Random(seed)
    out = {}
    for cls in classes:
        names = instances[cls]
        for k in range(tries_per_class):
            while True:
                off = (round(rng.uniform(-OFFSET_MAX, OFFSET_MAX), 3), round(rng.uniform(-OFFSET_MAX, OFFSET_MAX), 3))
                if all(abs(off[0] - a) > 0.005 or abs(off[1] - b) > 0.005 for a, b in HELDOUT_EXCLUDED):
                    break
            yaw = round(rng.uniform(-math.pi, math.pi), 3) if cls in YAW_CLASSES else None
            out[(cls, k)] = {"object": names[k % len(names)], "offset": off, "object_yaw": yaw}
    return out


def instruction(obj: dict) -> str:
    col = (obj.get("color") or "").strip()
    return f"pick up the {col + ' ' if col else ''}{WORDS.get(obj['class'], obj['class'])}"


def can_start(now_s: float, deadline_s: float | None, est_s: float) -> bool:
    """Start one more unit of work only if it ends by the deadline (None = no deadline)."""
    return deadline_s is None or now_s + est_s <= deadline_s


class EpisodeWriter:
    def __init__(self, root, index: int, meta: dict, encode=None):
        self.dir = Path(root) / f"{index:04d}_{meta.get('object', 'obj')}"
        (self.dir / "wrist").mkdir(parents=True, exist_ok=True)
        (self.dir / "body").mkdir(parents=True, exist_ok=True)
        self.meta = dict(meta)
        self.n = 0
        self._steps = open(self.dir / "steps.jsonl", "w")
        if encode is None:
            from .vision.frame_saver import _encode
            encode = lambda rgb: _encode(rgb, False, 92)            # noqa: E731
        self.encode = encode
        self.closed = False

    def _img(self, sub: str, rgb) -> str | None:
        if rgb is None:
            return None
        name = f"{sub}/{self.n:05d}.jpg"
        (self.dir / name).write_bytes(self.encode(rgb))
        return name

    def add(self, t: float, q, fingers, q_cmd, grip_cmd, wrist_rgb=None, body_rgb=None):
        if self.closed:
            return
        row = {"k": self.n, "t": round(float(t), 3), "q": [round(float(v), 5) for v in q],
               "fingers": [round(float(v), 5) for v in fingers],
               "q_cmd": None if q_cmd is None else [round(float(v), 5) for v in q_cmd],
               "grip_cmd": None if grip_cmd is None else float(grip_cmd),
               "wrist": self._img("wrist", wrist_rgb), "body": self._img("body", body_rgb)}
        self._steps.write(json.dumps(row) + "\n")
        self.n += 1

    def close(self, result: dict):
        if self.closed:
            return
        self._steps.close()
        out = result.get("outcome")
        self.meta.update({"outcome": out, "success": out == "success", "frames": self.n,
                          "detail": result.get("detail"), "time_s": result.get("time_s")})
        (self.dir / "meta.json").write_text(json.dumps(self.meta, indent=1, default=float))
        self.closed = True
