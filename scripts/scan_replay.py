#!/usr/bin/env python3
"""Offline DEV estimate for RosBackend.scan_mode = "needed" (2026-11-30): replay committed fetch GT tracks (gt_track.jsonl, ~1 s
samples, robot pose incl. yaw) through brain/ros/scan_coverage.ScanCoverage on the lab4 map, find the full scans the robot really
did (stays within 0.35 m for >= 15 s while turning >= 200 deg), and compare each scan's MEASURED duration with what 'needed' would do
from the coverage collected before it: dwell 2 s if unseen cells are in view + |arc| / wz + 2 s end dwell.

Approximation: the robot's camera cone is taken from the GT yaw at 1 s samples (the real camera sees ~15 frames/s); the detector's
actual sightings are not used. The estimate is the scan TIME only; whether objects are still confirmed while turning without the
intermediate dwells is for the Gazebo DEV check.

  python3 scripts/scan_replay.py docs/results/data/retest_1130b/fetch/mini_cone_3/gt_track.jsonl [...] [--map maps/lab4_map.yaml]
      [--places maps/lab4_fetch.places.yaml] [--wz 0.3 0.45] [--json OUT]
"""
import argparse
import json
import math
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from brain.ros.scan_coverage import ScanCoverage  # noqa: E402

DWELL_S = 2.0


def load_map(yaml_path: Path):
    m = yaml.safe_load(yaml_path.read_text())
    img = (yaml_path.parent / m["image"]).read_bytes()
    # binary or ascii PGM
    parts, i = [], 0
    while len(parts) < 4:
        while img[i:i + 1].isspace():
            i += 1
        if img[i:i + 1] == b"#":
            while img[i:i + 1] != b"\n":
                i += 1
            continue
        j = i
        while not img[j:j + 1].isspace():
            j += 1
        parts.append(img[i:j])
        i = j
    w, h, mx = int(parts[1]), int(parts[2]), int(parts[3])
    data = img[i + 1:]
    res, (ox, oy) = m["resolution"], m["origin"][:2]
    occ_t, free_t, neg = m.get("occupied_thresh", 0.65), m.get("free_thresh", 0.196), m.get("negate", 0)

    def cell(x, y):
        c, r = int((x - ox) / res), int((y - oy) / res)
        if not (0 <= c < w and 0 <= r < h):
            return None
        v = data[(h - 1 - r) * w + c]
        p = (v / mx) if neg else (mx - v) / mx
        return "occupied" if p > occ_t else "free" if p < free_t else "unknown"
    return cell


def scans_in(rows):
    """[(i_start, i_end)] of in-place turns: within 0.35 m of the start for >= 15 s, total |yaw change| >= 200 deg."""
    out, i = [], 0
    while i < len(rows) - 1:
        g0 = rows[i]["poses"]["gurdy"]
        j, turned = i, 0.0
        while j + 1 < len(rows):
            g = rows[j + 1]["poses"]["gurdy"]
            if math.hypot(g[0] - g0[0], g[1] - g0[1]) > 0.35:
                break
            turned += abs(math.remainder(g[3] - rows[j]["poses"]["gurdy"][3], 2 * math.pi))
            j += 1
        if rows[j]["sim"] - rows[i]["sim"] >= 15 and turned >= math.radians(200):
            out.append((i, j))
            i = j + 1
        else:
            i += 1
    return out


def room_of(places, x, y):
    for n, v in places.items():
        if v.get("kind") == "room" and "rect" in v:
            x0, y0, x1, y1 = v["rect"]
            if x0 <= x <= x1 and y0 <= y <= y1:
                return n
    return None


def replay(track: Path, cell, places, wzs):
    rows = [json.loads(ln) for ln in track.read_text().splitlines() if ln.strip()]
    align = track.parent / "chat" / "attempts_align.jsonl"     # search part only: before the first approach to the object
    if align.exists():
        starts = [r["t_nav_start"] for r in map(json.loads, align.read_text().splitlines()) if r.get("t_nav_start") is not None]
        if starts:
            rows = [r for r in rows if r["sim"] < min(starts)]
    rooms = {n: tuple(v["rect"]) for n, v in places.items() if v.get("kind") == "room" and "rect" in v}
    cov = ScanCoverage(rooms, cell)
    sc = scans_in(rows)
    res, k = [], 0
    for idx, (a, b) in enumerate(sc):
        while k < a:                                            # everything the camera looked at before this scan
            g, dt = rows[k]["poses"]["gurdy"], rows[k + 1]["sim"] - rows[k]["sim"]
            cov.observe(g[0], g[1], g[3], min(dt, 2.0))
            k += 1
        g = rows[a]["poses"]["gurdy"]
        room = room_of(places, g[0], g[1])
        need = cov.needed_arc(g[0], g[1], g[3], room) if room else None
        meas = rows[b]["sim"] - rows[a]["sim"]
        r = {"track": str(track), "scan": idx, "room": room, "t": rows[a]["sim"], "measured_s": round(meas, 1),
             "coverage_before": round(cov.coverage(room), 3) if room else None}
        if need is None:
            r["needed"] = None
        else:
            dwell, arc = need
            r["dwell_first"], r["arc_deg"] = dwell, round(math.degrees(arc), 1)
            for wz in wzs:
                r[f"needed_s@{wz}"] = round((DWELL_S if dwell else 0) + abs(arc) / wz + (DWELL_S if arc else 0), 1)
        res.append(r)
        while k < b:                                            # the scan itself also looked
            g, dt = rows[k]["poses"]["gurdy"], rows[k + 1]["sim"] - rows[k]["sim"]
            cov.observe(g[0], g[1], g[3], min(dt, 2.0))
            k += 1
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("tracks", nargs="+")
    ap.add_argument("--map", default=str(ROOT / "maps/lab4_map.yaml"))
    ap.add_argument("--places", default=str(ROOT / "maps/lab4_fetch.places.yaml"))
    ap.add_argument("--wz", type=float, nargs="+", default=[0.3, 0.45])
    ap.add_argument("--json", default="")
    a = ap.parse_args(argv)
    cell = load_map(Path(a.map))
    places = yaml.safe_load(Path(a.places).read_text())["places"]
    allr = []
    for t in a.tracks:
        allr += replay(Path(t), cell, places, a.wz)
    tot = {"scans": len(allr), "measured_s": round(sum(r["measured_s"] for r in allr), 1)}
    for wz in a.wz:
        tot[f"needed_s@{wz}"] = round(sum(r.get(f"needed_s@{wz}", r["measured_s"]) for r in allr), 1)
    out = {"scans": allr, "total": tot}
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1) + "\n")
    for r in allr:
        print(json.dumps(r))
    print("TOTAL", json.dumps(tot))


if __name__ == "__main__":
    main()
