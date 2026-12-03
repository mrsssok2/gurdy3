"""VLA training data export, pure part (no LeRobot import): recorded grasp episodes (gurdy_core.demo_recorder layout) ->
per-frame dicts for a LeRobot dataset. The LeRobot writing itself is scripts/vla_to_lerobot.py (runs on the Vast box).

  state  (6) = 5 arm joint positions (rad) + gripper opening = left + right finger (m; coupled fingers)
  action (6) = last commanded arm target (rad; the measured pose until the first command) + last gripper effort command (N;
               0 until the first command)
  images     = wrist + body RGB; a missing frame repeats the previous one; frames start at the first row with BOTH images.
Only ground-truth successes with a training seed (< demo_recorder.SEED_MAX) and >= MIN_FRAMES frames are selected."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from .demo_recorder import SEED_MAX

MIN_FRAMES = 10
STATE_NAMES = ["arm_yaw", "arm_shoulder", "arm_elbow", "arm_wrist_pitch", "arm_wrist_roll", "gripper_opening"]
ACTION_NAMES = STATE_NAMES[:5] + ["gripper_effort"]


def _episodes(roots):
    for root in roots:
        yield from sorted(Path(root).glob("chunk_*/*/meta.json"))
        yield from sorted(Path(root).glob("[0-9]*_*/meta.json"))


def _classify(meta_path) -> str:
    meta = json.loads(meta_path.read_text())
    if not meta.get("success"):
        return "fail"
    seed = meta.get("plan_seed", -1)
    if seed is None or not 0 <= int(seed) < SEED_MAX:
        return "seed"
    rows = [json.loads(x) for x in (meta_path.parent / "steps.jsonl").read_text().splitlines() if x.strip()]
    if len(rows) < MIN_FRAMES:
        return "short"
    span = float(rows[-1]["t"]) - float(rows[0]["t"])
    hz = float(meta.get("record_hz") or 10.0)
    if span <= 0 or abs((len(rows) - 1) / span / hz - 1) > 0.25:     # rows not at record_hz in SIM time (INC-20261202-06)
        return "rate"
    return "ok"


def select_episodes(roots) -> list[Path]:
    return [m.parent for m in _episodes(roots) if _classify(m) == "ok"]


def selection_report(roots) -> dict:
    out = {"recorded": 0, "success": 0, "selected": 0, "rejected_seed": 0, "rejected_short": 0, "rejected_rate": 0, "by_class": {}}
    for m in _episodes(roots):
        out["recorded"] += 1
        c = _classify(m)
        out["success"] += c != "fail"
        out["rejected_seed"] += c == "seed"
        out["rejected_short"] += c == "short"
        out["rejected_rate"] += c == "rate"
        if c == "ok":
            out["selected"] += 1
            cls = json.loads(m.read_text()).get("class", "?")
            out["by_class"][cls] = out["by_class"].get(cls, 0) + 1
    return out


def episode_frames(ep_dir):
    """Yield {t, state, action, wrist, body, task}; wrist / body are file paths (relative to ep_dir)."""
    ep_dir = Path(ep_dir)
    meta = json.loads((ep_dir / "meta.json").read_text())
    rows = [json.loads(x) for x in (ep_dir / "steps.jsonl").read_text().splitlines() if x.strip()]
    last = {"wrist": None, "body": None}
    started = False
    for r in rows:
        for k in last:
            if r.get(k):
                last[k] = r[k]
        if not started:
            if not (r.get("wrist") and r.get("body")):
                continue
            started = True
        q = [float(v) for v in r["q"]]
        state = np.array(q + [float(sum(r["fingers"]))], dtype=np.float32)
        arm_cmd = r["q_cmd"] if r.get("q_cmd") is not None else q
        action = np.array([float(v) for v in arm_cmd] + [float(r["grip_cmd"] or 0.0)], dtype=np.float32)
        yield {"t": round(float(r["t"]) - float(rows[0]["t"]), 3), "state": state, "action": action,
               "wrist": last["wrist"], "body": last["body"], "task": meta.get("instruction", "pick up the object")}


def split(names, val_frac: float = 0.1) -> dict:
    """Deterministic train / val split by name hash (no RNG state)."""
    out = {"train": [], "val": []}
    for n in sorted(names):
        h = int(hashlib.sha256(str(n).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
        out["val" if h < val_frac else "train"].append(n)
    return out


# Camera names: our dataset keys -> the policy's input keys. lerobot/smolvla_base expects camera1/2/3; vla_v1 was trained with
# lerobot-train --rename_map of exactly this map (box 2026-12-03, INC-20261203-05). EVERY consumer of a vla_v1-family policy (the
# laptop inference check, the ROS runtime, the VLA eval) must feed body -> camera1, wrist -> camera2 through to_policy_keys().
CAMERA_MAP = {"observation.images.body": "observation.images.camera1",
              "observation.images.wrist": "observation.images.camera2"}


def to_policy_keys(obs: dict, policy_image_keys) -> dict:
    """Rename our camera keys with CAMERA_MAP; refuses when a mapped camera is not a policy input (wrong checkpoint / map)."""
    out = {}
    for k, v in obs.items():
        nk = CAMERA_MAP.get(k, k)
        if k in CAMERA_MAP and nk not in policy_image_keys:
            raise KeyError(f"{k} -> {nk}: not an image input of this policy ({sorted(policy_image_keys)})")
        out[nk] = v
    return out


def rename_map_json() -> str:
    import json
    return json.dumps(CAMERA_MAP)


def lerobot_features(h: int, w: int, videos: bool = True) -> dict:
    img = {"dtype": "video" if videos else "image", "shape": (h, w, 3), "names": ["height", "width", "channels"]}
    return {"observation.images.wrist": dict(img), "observation.images.body": dict(img),
            "observation.state": {"dtype": "float32", "shape": (6,), "names": STATE_NAMES},
            "action": {"dtype": "float32", "shape": (6,), "names": ACTION_NAMES}}
