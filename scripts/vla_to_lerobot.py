#!/usr/bin/env python3
"""Recorded grasp episodes -> LeRobot dataset (runs on the Vast box, lerobot==0.4.2; API: LeRobotDataset.create / add_frame /
save_episode / finalize). Pure part: gurdy_core.vla_export.
    vla_to_lerobot.py --episodes LIST.txt --out ROOT --repo-id gurdy/vla_demos_v1 [--no-videos] [--limit N]
LIST.txt = one episode dir per line (from vla_export.split). Exit 0 = dataset written + finalized."""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gurdy_core"))
from gurdy_core import vla_export as X  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--repo-id", default="gurdy/vla_demos_v1")
    ap.add_argument("--fps", type=int, default=10)
    ap.add_argument("--no-videos", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    from lerobot.datasets.lerobot_dataset import LeRobotDataset
    from PIL import Image
    eps = [Path(x) for x in Path(a.episodes).read_text().split() if x.strip()]
    if a.limit:
        eps = eps[:a.limit]
    ds = LeRobotDataset.create(repo_id=a.repo_id, fps=a.fps, features=X.lerobot_features(240, 320, not a.no_videos),
                               root=a.out, robot_type="gurdy_arm5", use_videos=not a.no_videos)
    n_fr = 0
    for i, ep in enumerate(eps):
        for f in X.episode_frames(ep):
            ds.add_frame({"observation.images.wrist": np.asarray(Image.open(ep / f["wrist"]).convert("RGB")),
                          "observation.images.body": np.asarray(Image.open(ep / f["body"]).convert("RGB")),
                          "observation.state": f["state"], "action": f["action"], "task": f["task"]})
            n_fr += 1
        ds.save_episode()
        if i % 25 == 0:
            print(f"episode {i + 1}/{len(eps)}, frames {n_fr}", flush=True)
    ds.finalize()
    print(f"DONE {len(eps)} episodes, {n_fr} frames -> {a.out}")


if __name__ == "__main__":
    main()
