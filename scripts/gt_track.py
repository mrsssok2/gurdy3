#!/usr/bin/env python3
"""Ground-truth object poses OVER TIME during a fetch try (sim only, grader side; 2026-11-29, INC-20261129-04: the toolbox was
knocked over in 2 of 4 approaches and the before / after poses could not say which motion did it).

ONE long-lived subscription (mode "stream", default): a single `docker exec ... gz topic -e -t /world/<world>/pose/info` for the
whole try; every PERIOD s (wall) the NEXT complete message is parsed and written, all others are skipped unparsed. (Mode "poll" =
one `gz topic -e -n 1` per sample, as gt_pose() in scripts/lib_fetch_run.sh: retest_1129b_r1 measured it at ~2.1 s per sample and
the sim fell from ~0.55-0.6 to 0.25 x real time, load1 20 -> 28 on 12 CPUs -- the try then ran out of wall time. Do not use poll for
whole tries.) One JSON line per kept message, fsync'd:
  {"wall": unix s, "sim": header stamp s, "poses": {name: [x, y, z, yaw, tilt_deg]}}   for the robot + every model in NAMES / f_*
tilt_deg = angle between the model's z axis and the world's (0 standing, 90 on its side). The robot's own clock (/clock) is the sim
stamp, so the samples line up with the fetch logs (attempts_align.jsonl 't', sightings 't' are sim seconds too).

  python3 scripts/gt_track.py OUT.jsonl [--period 1.0] [--mode stream|poll] [--world lab4_fetch] [--container gurdy3_agent] [--names ...]
  (SIGTERM / SIGINT: clean stop)

  python3 scripts/gt_track.py --report OUT.jsonl --model f_yellow_mini_toolbox [--align attempts_align.jsonl]
      first sample where the model moved > 2 cm or tilted > 10 deg, the robot pose then, and the approach phase it falls into
"""
import argparse
import json
import math
import os
import re
import signal
import subprocess
import sys
import threading
import time

MOVED_M, TILT_DEG = 0.02, 10.0


def _num(block: str, key: str) -> float:
    m = re.search(r"(?<![a-z_])" + key + r": ([-0-9.e+]+)", block)
    return float(m.group(1)) if m else 0.0                 # protobuf text omits zero fields


def _sub(block: str, name: str) -> str | None:
    m = re.search(name + r" \{([^}]*)\}", block)
    return m.group(1) if m else None


def parse_pose_info(text: str, keep=None) -> dict:
    """gz.msgs.Pose_V text -> {"sim": s | None, "poses": {name: [x, y, z, yaw, tilt_deg]}}; keep(name) -> bool filters."""
    sim = None
    head, _, _ = text.partition("\npose {")
    st = re.search(r"stamp \{([^}]*)\}", head)
    if st:
        sim = _num(st.group(1), "sec") + 1e-9 * _num(st.group(1), "nsec")
    poses = {}
    for blk in re.split(r"(?:^|\n)pose \{", text)[1:]:
        m = re.search(r"name: \"([^\"]+)\"", blk)
        if not m or (keep and not keep(m.group(1))):
            continue
        p, q = _sub(blk, "position"), _sub(blk, "orientation")
        x, y, z = (_num(p, "x"), _num(p, "y"), _num(p, "z")) if p is not None else (0.0, 0.0, 0.0)
        if q is not None:
            qx, qy, qz = _num(q, "x"), _num(q, "y"), _num(q, "z")
            qw = _num(q, "w") if re.search(r"(?<![a-z_])w: ", q) else 0.0
        else:
            qx = qy = qz = 0.0
            qw = 1.0
        yaw = math.atan2(2 * (qw * qz + qx * qy), 1 - 2 * (qy * qy + qz * qz))
        zz = 1 - 2 * (qx * qx + qy * qy)                    # world z of the body z axis
        tilt = math.degrees(math.acos(max(-1.0, min(1.0, zz))))
        poses[m.group(1)] = [round(x, 4), round(y, 4), round(z, 4), round(yaw, 4), round(tilt, 1)]
    return {"sim": None if sim is None else round(sim, 3), "poses": poses}


def first_disturbance(samples: list[dict], model: str) -> dict | None:
    """First sample where `model` moved > MOVED_M from its first sampled pose or tilted > TILT_DEG more; with the robot pose then and
    the last sample before (the disturbance happened between the two)."""
    base, prev = None, None
    for s in samples:
        p = s["poses"].get(model)
        if p is None:
            continue
        if base is None:
            base, prev = p, s
            continue
        moved = math.hypot(p[0] - base[0], p[1] - base[1])
        if moved > MOVED_M or p[4] - base[4] > TILT_DEG:
            return {"sim": s["sim"], "sim_before": prev["sim"], "moved_m": round(moved, 3), "tilt_deg": p[4], "pose": p,
                    "robot": s["poses"].get("gurdy"), "robot_before": prev["poses"].get("gurdy")}
        prev = s
    return None


PHASES = ("t_nav_start", "t_nav_done", "t_turn_done", "t_backup_done", "t_reapproach_done")


def phase_of(sim: float, align_records: list[dict]) -> str:
    """Which approach phase a sim time falls in (attempts_align.jsonl approach records with t_* stamps, 2026-11-29)."""
    for r in align_records:
        if r.get("approach") != "done" or "t_nav_start" not in r:
            continue
        ts = [(k, r[k]) for k in PHASES if r.get(k) is not None]
        if sim < ts[0][1]:
            continue
        for (k0, t0), (k1, t1) in zip(ts, ts[1:]):
            if t0 <= sim <= t1:
                return {"t_nav_done": "Nav2 approach", "t_turn_done": "turn round", "t_backup_done": "back-up",
                        "t_reapproach_done": "re-approach (walk to the grasp zone)"}[k1]
        if sim <= r["t"]:
            return "after the approach, before the alignment record"
    aligns = [r for r in align_records if "align" in r]
    if aligns and sim <= max(r["t"] for r in aligns):
        return "wrist alignment / grasp"
    done = [r["t"] for r in align_records if r.get("approach") == "done" and "t_nav_start" in r and sim > r["t"]]
    if done:              # the grasp / lift / carry come after the last alignment record (retest_1129b_r2: robot standing still)
        return "after the approach (alignment / grasp / lift)"
    return "unknown (no phase stamps cover it)"


def stream_loop(out, period, world, container, names, cmd=None):
    """One subscription for the whole try; keeps the first complete message after each period, skips the rest unparsed.
    `cmd` replaces the docker / gz command (tests feed synthetic messages through the same code path)."""
    keep = lambda n: n in names or n.startswith("f_") or n == "gurdy"       # noqa: E731
    cmd = cmd or ["docker", "exec", container, "/entrypoint.sh", "gz", "topic", "-e", "-t", f"/world/{world}/pose/info"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, text=True, bufsize=1)

    def stop(*_):
        proc.terminate()
    for sg in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sg, stop)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    due = 0.0
    try:
        buf, collecting = [], False
        for ln in proc.stdout:
            if ln.startswith("header {"):                 # a new message starts: finish the one being collected
                if collecting and buf:
                    d = {"wall": round(time.time(), 2), **parse_pose_info("".join(buf), keep)}
                    os.write(fd, (json.dumps(d) + "\n").encode())
                    os.fsync(fd)
                    due = time.time() + period
                buf, collecting = [], time.time() >= due
            if collecting:
                buf.append(ln)
        if collecting and buf:                            # the stream ended (stop / container gone): keep the last message
            os.write(fd, (json.dumps({"wall": round(time.time(), 2), **parse_pose_info("".join(buf), keep)}) + "\n").encode())
            os.fsync(fd)
    finally:
        os.close(fd)
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


def sample_loop(out, period, world, container, names):
    keep = lambda n: n in names or n.startswith("f_") or n == "gurdy"       # noqa: E731
    stop = threading.Event()
    for sg in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sg, lambda *_: stop.set())
    cmd = ["docker", "exec", container, "/entrypoint.sh", "timeout", "8", "gz", "topic", "-e", "-n", "1", "-t", f"/world/{world}/pose/info"]
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        while not stop.is_set():
            t0 = time.time()
            try:
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=12)
                d = {"wall": round(t0, 2), **parse_pose_info(r.stdout, keep)}
                if not d["poses"]:
                    d["err"] = (r.stderr or "no poses")[-160:]
            except Exception as e:  # noqa: BLE001
                d = {"wall": round(t0, 2), "sim": None, "poses": {}, "err": str(e)[:160]}
            os.write(fd, (json.dumps(d) + "\n").encode())
            os.fsync(fd)
            stop.wait(max(0.0, period - (time.time() - t0)))
    finally:
        os.close(fd)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?")
    ap.add_argument("--period", type=float, default=1.0)
    ap.add_argument("--mode", choices=("stream", "poll"), default="stream")
    ap.add_argument("--world", default="lab4_fetch")
    ap.add_argument("--container", default="gurdy3_agent")
    ap.add_argument("--names", nargs="*", default=[])
    ap.add_argument("--report", metavar="JSONL")
    ap.add_argument("--model")
    ap.add_argument("--align", metavar="attempts_align.jsonl")
    a = ap.parse_args()
    if a.report:
        samples = [json.loads(x) for x in open(a.report) if x.strip()]
        samples = [s for s in samples if s.get("sim") is not None and s.get("poses")]
        d = first_disturbance(samples, a.model)
        if d is None:
            print(f"{a.model}: not disturbed in {len(samples)} samples")
            return
        recs = [json.loads(x) for x in open(a.align) if x.strip()] if a.align else []
        d["phase"] = phase_of(d["sim"], recs) if recs else "unknown (no --align)"
        print(json.dumps(d))
        return
    if not a.out:
        ap.error("OUT.jsonl required")
    (stream_loop if a.mode == "stream" else sample_loop)(a.out, a.period, a.world, a.container, set(a.names))


if __name__ == "__main__":
    sys.exit(main())
