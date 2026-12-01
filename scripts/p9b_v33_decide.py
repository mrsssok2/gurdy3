#!/usr/bin/env python3
"""Switch the runtime detector det_v32_s -> det_v33_s (Phase 9b v3.3: far mini cones) ONLY if ALL hold:
  (1) det_v33_s.onnx exists and passes the agreed acceptance (scripts/p9b_report.py --json: old classes + v3 small-class targets);
  (2) FAR: its mini-cone recall on the synth_v33_far TEST split >= det_v32_s's + FAR_GAIN (absolute);
  (3) NO REGRESSION: its coloured mini-cone recall on the synth_v32 test sets >= det_v32_s's - COL_DROP (absolute).
Recalls from vision/recall_by_distance.py --only mini_cone --json (recall_all). Otherwise det_v32_s stays. Decision only unless
--apply (edits DEFAULT_MODEL in detector_node.py, rollback line kept). Idempotent: an existing decision file is reused.

    python3 scripts/p9b_v33_decide.py --verdict V.json --far-new A.json --far-old B.json --col-new C.json --col-old D.json \\
        --out decision.json [--apply]
"""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NODE = ROOT / "ros2_ws/src/gurdy_perception/gurdy_perception/detector_node.py"
FAR_GAIN, COL_DROP = 0.10, 0.02
NEW, OLD = "det_v33_s", "det_v32_s"
LINE = (f'DEFAULT_MODEL = "{NEW}.onnx"  # 12 classes (Phase 9b v3.3: far mini cones); '
        f'rollback: model:={OLD}.onnx (or det_v31_s.onnx / det_v3_s.onnx / det_v2_s.onnx)')


def decide(verdict: dict, far_new: dict, far_old: dict, col_new: dict, col_old: dict, onnx_exists: bool) -> dict:
    fn, fo, cn, co = (d.get("recall_all") for d in (far_new, far_old, col_new, col_old))
    acc = bool(verdict.get(NEW))
    far_ok = None not in (fn, fo) and fn >= fo + FAR_GAIN - 1e-9
    col_ok = None not in (cn, co) and cn >= co - COL_DROP - 1e-9
    why = []
    if not onnx_exists:
        why.append(f"models/detector/{NEW}.onnx missing")
    if not acc:
        why.append("acceptance FAIL (old classes or v3 small-class targets)")
    if not far_ok:
        why.append(f"far mini-cone recall {fn} < {OLD} {fo} + {FAR_GAIN}")
    if not col_ok:
        why.append(f"coloured mini-cone recall {cn} < {OLD} {co} - {COL_DROP}")
    switch = onnx_exists and acc and far_ok and col_ok
    return {"switch": switch, "model": NEW if switch else OLD, "acceptance": acc, "far_new": fn, "far_old": fo,
            "coloured_new": cn, "coloured_old": co, "far_gain_needed": FAR_GAIN, "coloured_drop_allowed": COL_DROP, "why_not": why}


def apply(model: str, node: Path = NODE) -> bool:
    src = node.read_text()
    new = re.sub(r'^DEFAULT_MODEL = "[^"]+".*$', LINE, src, count=1, flags=re.M)
    if model != NEW or new == src:
        return False
    node.write_text(new)
    return True


def main(argv=None):
    ap = argparse.ArgumentParser()
    for k in ("verdict", "far-new", "far-old", "col-new", "col-old", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    out = Path(a.out)
    if out.exists():
        d = json.loads(out.read_text())
    else:
        load = lambda p: json.loads(Path(p).read_text()) if Path(p).exists() else {}     # noqa: E731
        d = decide(load(a.verdict), load(a.far_new), load(a.far_old), load(a.col_new), load(a.col_old),
                   (ROOT / f"models/detector/{NEW}.onnx").exists())
        out.write_text(json.dumps(d))
    changed = apply(d["model"]) if a.apply else False
    print(f"runtime detector: {d['model']} ({'SWITCHED' if d['switch'] else 'kept ' + OLD}"
          f"{'; detector_node.py updated' if changed else ''}){'; ' + '; '.join(d['why_not']) if d['why_not'] else ''}")


if __name__ == "__main__":
    main()
