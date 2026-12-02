"""Per-frame latency of a detector ONNX through the runtime path (gurdy_core OnnxDetector: letterbox + inference + decode), on
real test images (320x240). Records the provider ACTUALLY used (onnxruntime falls back to CPU silently).

    python3 vision/bench_onnx.py --model models/detector/det_v34_s.onnx --data datasets/synth_v33_far --providers cuda \\
        --n 300 --warmup 30 --json out.json
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def stats(ms: list) -> dict:
    s = sorted(ms)
    q = lambda p: s[min(len(s) - 1, int(round(p * (len(s) - 1))))]      # noqa: E731
    return {"n": len(s), "median_ms": q(0.5), "p95_ms": q(0.95), "mean_ms": sum(s) / len(s), "max_ms": s[-1]}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--data", required=True, help="dataset dir; images/test/*.jpg|png")
    ap.add_argument("--providers", choices=("cuda", "cpu"), default="cuda")
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--warmup", type=int, default=30)
    ap.add_argument("--json", required=True)
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT / "gurdy_core"))
    import numpy as np
    from PIL import Image
    from gurdy_core.vision.classes import CLASSES_V3
    from gurdy_core.vision.detector import OnnxDetector
    prov = "CUDAExecutionProvider" if a.providers == "cuda" else "CPUExecutionProvider"
    det = OnnxDetector(a.model, prov, conf=0.35, names=CLASSES_V3)
    used = det.provider
    imgs = sorted([*Path(a.data, "images/test").glob("*.jpg"), *Path(a.data, "images/test").glob("*.png")])
    if not imgs:
        raise SystemExit(f"no test images in {a.data}")
    frames = [np.asarray(Image.open(p).convert("RGB")) for p in imgs[: max(1, min(len(imgs), 100))]]
    ms = []
    for i in range(a.warmup + a.n):
        t = time.perf_counter()
        det(frames[i % len(frames)])
        if i >= a.warmup:
            ms.append((time.perf_counter() - t) * 1000)
    out = {"model": Path(a.model).name, "provider": used, "input_hw": list(det.hw), "frame_hw": list(frames[0].shape[:2]), **stats(ms)}
    Path(a.json).write_text(json.dumps(out, indent=1))
    print(json.dumps(out))


if __name__ == "__main__":
    main()
