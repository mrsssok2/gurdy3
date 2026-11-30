#!/usr/bin/env python3
"""Morning summary of scripts/overnight_1129.sh -> docs/results/overnight_1129.md.

    python3 scripts/overnight_1129_report.py OUT_DIR [--out SUMMARY.md]
Sections: blocks (from events.jsonl: rc, wall, attempts, skips), a) fetch (the try table + GT disturbance table of
scripts/overnight_1128_report.py on OUT/fetch), b) VLN (OUT/vln/report.md + summary.json), c) VLM (OUT/vlm/report.md),
system monitor extremes (OUT/monitor), Ollama after the unload. Fetch success is from Gazebo ground truth, never from the reply.
"""
import argparse
import glob
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def jl(p):
    p = Path(p)
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def section_after(md: str, head: str) -> str:
    """The text of the markdown section starting with `head` up to the next '## ' heading."""
    i = md.find(head)
    if i < 0:
        return ""
    k = md.find("\n", i)                          # the rest of the heading line is part of the heading
    k = len(md) if k < 0 else k
    j = md.find("\n## ", k)
    return md[k:j if j > 0 else None].strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    D = Path(a.out_dir)
    ev = jl(D / "events.jsonl")
    L = ["# Overnight 2026-11-29: fetch retest + first VLN Gazebo dev run + VLM GPU eval", "",
         f"Output `{D}`. No training in this run. Fetch success = Gazebo ground truth. VLN = 3 DEV episodes (never a held-out result).", ""]

    # ---- blocks
    L += ["## Blocks", "", "| block | runs | last rc | wall (min, all runs) | outcome |", "|---|---|---|---|---|"]
    for b in ("fetch", "vln", "vlm"):
        ends = [e for e in ev if e.get("type") == "block_end" and e.get("block") == b]
        skip = next((e for e in ev if e.get("type") == "block_skip" and e.get("block") == b), None)
        started = any(e.get("type") == "block_start" and e.get("block") == b for e in ev)
        if not started:
            L.append(f"| {b} | 0 | - | - | not run (SKIP_{b.upper()}=1 or the run ended before it) |")
            continue
        wall = sum(int(e.get("wall_s", 0)) for e in ends) / 60
        out = f"SKIPPED: {skip['reason']}" if skip else ("ran" if ends else "started, no end recorded (interrupted?)")
        L.append(f"| {b} | {len(ends)} | {ends[-1]['rc'] if ends else '-'} | {wall:.0f} | {out} |")
    unl = next((e for e in ev if e.get("type") == "ollama_unloaded"), None)
    L += ["", f"Ollama after the final unload: {'not checked (run ended early)' if unl is None else (unl.get('still_loaded') or 'no model loaded')}.", ""]

    # ---- a) fetch
    L += ["## a) Fetch retest: mini_toolbox_1/2/3 + mini_cone_1/2/3 (GT pose track on)", ""]
    F = D / "fetch"
    if (F / "fetch" / "tries.jsonl").exists():
        try:
            r = subprocess.run([sys.executable, str(HERE / "overnight_1128_report.py"), str(F), "--out", "/dev/null"],
                               capture_output=True, text=True, timeout=120)
            body = section_after(r.stdout, "## b) Full fetch")
            L += [body or f"(fetch report failed: {r.stderr.strip()[-300:]})", ""]
        except Exception as e:  # noqa: BLE001
            L += [f"(fetch report failed: {e})", ""]
    else:
        L += ["No fetch results.", ""]

    # ---- b) VLN
    L += ["## b) VLN Gazebo dev run (3 DEV episodes, keyword planner, graded from GT)", ""]
    V = D / "vln"
    if (V / "report.md").exists():
        L += [(V / "report.md").read_text().strip(), ""]
    elif list(V.glob("episodes/*.json")):
        L += ["No report.md; episode results:", ""] + [f"* {p.stem}: {json.loads(p.read_text()).get('status')}"
                                                      for p in sorted(V.glob("episodes/*.json"))] + [""]
    else:
        L += ["No VLN results.", ""]

    # ---- c) VLM
    L += ["## c) VLM GPU eval (describe_view candidates)", ""]
    M = D / "vlm"
    if (M / "report.md").exists():
        L += [(M / "report.md").read_text().strip(), ""]
    else:
        tail = (D / "logs" / "vlm.out").read_text().strip().splitlines()[-3:] if (D / "logs" / "vlm.out").exists() else []
        L += ["No VLM results." + (f" Last log lines: {' / '.join(tail)}" if tail else ""), ""]

    # ---- monitor
    mon = [x for f in sorted(glob.glob(str(D / "monitor" / "*.jsonl"))) for x in jl(f)]
    L += ["## System monitor (10 s, fsync'd)", ""]
    if mon:
        def ext(k, f):
            v = [x[k] for x in mon if isinstance(x.get(k), (int, float))]
            return f(v) if v else None
        L += [f"{len(mon)} samples {mon[0].get('t')} .. {mon[-1].get('t')}: WSL available min {ext('mem_avail_mb', min)} MB, swap max "
              f"{ext('swap_used_mb', max)} MB, Windows free min {ext('win_free_mb', min)} MB, GPU temperature max "
              f"{ext('gpu_temperature_gpu', max)} C, power max {ext('gpu_power_draw', max)} W, VRAM max {ext('gpu_memory_used', max)} MB, "
              f"AC offline samples {sum(1 for x in mon if x.get('ac_online') is False)}, collector errors {sum(1 for x in mon if x.get('err'))}.", ""]
    else:
        L += ["No monitor samples (DRY_RUN or SYSMON=0).", ""]
    md = "\n".join(L) + "\n"
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(md)
    print(md)


if __name__ == "__main__":
    main()
