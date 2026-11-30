#!/usr/bin/env python3
"""Per-try limit of the unattended fetch harness, in SIM seconds (INC-20261130-01).

The harness used to cut every try at TRY_TIMEOUT_S = 1800 WALL seconds while the robot's coverage search may run up to
FetchConfig.search_max_s = 2400 SIM seconds: at a sim/wall ratio of 0.19 (other projects' CPU jobs) the retest of mini_cone_3
was cut after 346 sim s, still in room B -- it could not pass by design. Now: limit = search_max_s + margin (approach, grasp,
carry), measured on the sim clock; wall time is only a hang guard (the sim clock stopped advancing).

  fetch_sim_limit.py search-max            -> FetchConfig.search_max_s, read from brain/ros/fetch_robot.py (no import: no rclpy)
  fetch_sim_limit.py limit [MARGIN_S]      -> search_max_s + MARGIN_S (default 600)
  fetch_sim_limit.py clock                 -> sim seconds from a gz.msgs.Clock text on stdin ('' if none)
  fetch_sim_limit.py last-sim FILE         -> the "sim" of the last gt_track.jsonl sample ('' if none)
"""
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MARGIN_S = 600.0


def search_max_s(src: Path = ROOT / "brain/ros/fetch_robot.py") -> float:
    tree = ast.parse(src.read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "FetchConfig":
            for st in node.body:
                if isinstance(st, ast.AnnAssign) and getattr(st.target, "id", None) == "search_max_s":
                    return float(ast.literal_eval(st.value))
    raise SystemExit("FetchConfig.search_max_s not found in " + str(src))


def limit_s(margin_s: float = MARGIN_S) -> float:
    return search_max_s() + float(margin_s)


def clock_sim(text: str):
    m = re.search(r"sim\s*\{([^}]*)\}", text)
    if not m:
        return None
    num = lambda k: float((re.search(k + r":\s*([-0-9.e]+)", m.group(1)) or [0, 0])[1])
    return round(num("sec") + 1e-9 * num("nsec"), 3)


def last_sim(path: str):
    try:
        lines = Path(path).read_text().splitlines()
    except OSError:
        return None
    for ln in reversed(lines):
        try:
            v = json.loads(ln).get("sim")
        except ValueError:
            continue
        if v is not None:
            return v
    return None


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "search-max":
        print(f"{search_max_s():g}")
    elif cmd == "limit":
        print(f"{limit_s(float(argv[2]) if len(argv) > 2 else MARGIN_S):g}")
    elif cmd == "clock":
        v = clock_sim(sys.stdin.read())
        print("" if v is None else v)
    elif cmd == "last-sim":
        v = last_sim(argv[2])
        print("" if v is None else v)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
