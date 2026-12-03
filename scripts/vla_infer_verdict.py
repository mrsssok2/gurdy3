#!/usr/bin/env python3
"""Verdict of the VLA laptop inference check from its files alone (rule fixed before the run: docs/results/vla_infer_check.md).
  python3 scripts/vla_infer_verdict.py RUN_DIR        -> RUN_DIR/verdict.json + one line on stdout
RUN_DIR: bf16.json (scripts/vla_infer_check.py, primary), gpu_mem.csv (host nvidia-smi samples: unix_s,mib), phases.txt
(name start_unix end_unix lines: baseline / bf16 / fp32), stack_alive.txt ('yes' if the runtime set was still up after the bf16 run).
Missing data = FAIL (never a pass by default)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

MAX_FULL_P95_MS = 100.0      # one full inference (new action chunk) fits in one 10 Hz control period
MAX_GPU_MIB = 5120           # whole-GPU memory.used, runtime set + VLA together (Phase 5 budget rule, 5 GB)


def phases(run: Path) -> dict:
    out = {}
    p = run / "phases.txt"
    if p.exists():
        for line in p.read_text().splitlines():
            f = line.split()
            if len(f) == 3:
                out[f[0]] = (float(f[1]), float(f[2]))
    return out


def peak_mib(run: Path, window) -> int | None:
    p = run / "gpu_mem.csv"
    if window is None or not p.exists():
        return None
    vals = []
    for line in p.read_text().splitlines():
        try:
            t, m = line.split(",")[:2]
            t, m = float(t), float(m)
        except ValueError:
            continue
        if window[0] <= t <= window[1]:
            vals.append(m)
    return int(max(vals)) if vals else None


def verdict(run) -> dict:
    run = Path(run)
    ph = phases(run)
    why = []
    res = {}
    try:
        res = json.loads((run / "bf16.json").read_text())
    except (OSError, ValueError):
        why.append("no bf16 result")
    p95 = (res.get("full_ms") or {}).get("p95")
    gpu = peak_mib(run, ph.get("bf16"))
    base = peak_mib(run, ph.get("baseline"))
    alive = (run / "stack_alive.txt").exists() and (run / "stack_alive.txt").read_text().strip() == "yes"
    if p95 is None:
        why.append("no full-inference p95")
    elif p95 > MAX_FULL_P95_MS:
        why.append(f"full inference p95 {p95} ms > {MAX_FULL_P95_MS}")
    if gpu is None:
        why.append("no GPU memory samples during the bf16 run")
    elif gpu > MAX_GPU_MIB:
        why.append(f"peak GPU memory {gpu} MiB > {MAX_GPU_MIB}")
    if not alive:
        why.append("runtime set not confirmed up after the bf16 run")
    fp32 = None
    try:
        fp32 = json.loads((run / "fp32.json").read_text())
    except (OSError, ValueError):
        pass
    return {"pass": not why, "why_not": why, "primary": "bf16", "full_ms_p95": p95,
            "full_ms_median": (res.get("full_ms") or {}).get("median"), "step_hz": res.get("step_hz"),
            "peak_gpu_mib": gpu, "baseline_gpu_mib": base, "runtime_set_up": alive,
            "fp32_info": None if fp32 is None else {"full_ms": fp32.get("full_ms"), "step_hz": fp32.get("step_hz"),
                                                    "peak_gpu_mib": peak_mib(run, ph.get("fp32"))},
            "limits": {"full_ms_p95": MAX_FULL_P95_MS, "gpu_mib": MAX_GPU_MIB}}


def main(argv=None):
    run = Path((argv or sys.argv[1:])[0])
    v = verdict(run)
    (run / "verdict.json").write_text(json.dumps(v, indent=1))
    print(("PASS" if v["pass"] else "FAIL") + (": " + "; ".join(v["why_not"]) if v["why_not"] else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
