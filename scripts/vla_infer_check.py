#!/usr/bin/env python3
"""VLA laptop inference check (rule 4 of docs/results/vla_plan.md; pass rule fixed BEFORE the run in docs/results/vla_infer_check.md).

Runs INSIDE gurdy3/vla:cuda (docker/vla/Dockerfile). Loads the BASE SmolVLA checkpoint (lerobot/smolvla_base; the fine-tuned one has
the same architecture, so the same compute) and times inference on random inputs shaped like ours: 2 cameras 240x320 RGB, a
6-value state, the task "pick up the red cube". Weights from $HF_HOME (prepared by scripts/vla_infer_check.sh prepare).

Measured per dtype:
  full_ms   one FULL inference (policy.reset() first, so select_action computes a new action chunk), INCLUDING the preprocessor
            (normalisation + tokenizer): the worst case a 10 Hz control step sees at a chunk boundary
  step_hz   the amortised rate of select_action over STEPS consecutive steps (action queue as configured: n_action_steps)
  torch_peak_mib   torch.cuda.max_memory_allocated (this process only; whole-GPU usage is sampled by the host script)

  python3 scripts/vla_infer_check.py --dtype bf16 --n 100 --out /out/bf16.json
  python3 scripts/vla_infer_check.py --device cpu --n 2 --steps 0 --out /out/cpu_dry.json     (API dry run, no timing claim)
"""
from __future__ import annotations

import sys
import os
import argparse
import json
import statistics
import time


def percentile(xs, q):
    xs = sorted(xs)
    if not xs:
        return None
    k = (len(xs) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--checkpoint", default="lerobot/smolvla_base")
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--dtype", default="bf16", choices=["bf16", "fp32"])
    ap.add_argument("--n", type=int, default=100, help="timed full inferences (after --warmup)")
    ap.add_argument("--warmup", type=int, default=5)
    ap.add_argument("--steps", type=int, default=300, help="consecutive select_action steps for the amortised rate (0 = skip)")
    ap.add_argument("--cameras", type=int, default=2)
    ap.add_argument("--threads", type=int, default=2, help="torch CPU threads (the laptop runs Gazebo at the same time)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)

    import torch
    torch.set_num_threads(a.threads)
    from lerobot.policies.factory import make_pre_post_processors
    from lerobot.policies.smolvla.modeling_smolvla import SmolVLAPolicy

    dev = torch.device(a.device)
    dtype = torch.bfloat16 if a.dtype == "bf16" else torch.float32
    t_load = time.time()
    policy = SmolVLAPolicy.from_pretrained(a.checkpoint)
    policy.to(dev)
    if dtype != torch.float32:
        policy.to(dtype)
    policy.eval()
    # the saved preprocessor pins its device step to 'cuda' (training box); use the device of THIS run (INC-20261203-12: the CPU
    # prepare failed on it). On the GPU run this is 'cuda' = the saved value: the measured path is unchanged.
    pre, post = make_pre_post_processors(policy.config, pretrained_path=a.checkpoint,
                                         preprocessor_overrides={"device_processor": {"device": str(dev)}})
    load_s = time.time() - t_load

    feats = policy.config.input_features
    img_keys = [k for k, f in feats.items() if k.startswith("observation.image")]
    state_keys = [k for k, f in feats.items() if k == "observation.state"]
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gurdy_core"))
    from gurdy_core.vla_export import CAMERA_MAP, to_policy_keys      # same camera mapping as training (INC-20261203-05)
    ours = list(CAMERA_MAP)[: a.cameras]                               # body, wrist
    use_imgs = [CAMERA_MAP[k] for k in ours]
    g = torch.Generator().manual_seed(0)

    def sample():
        b = {"task": "pick up the red cube"}
        for k in ours:
            b[k] = torch.rand(3, 240, 320, generator=g)                       # our cameras: 320x240 RGB in [0, 1]
        for k in state_keys:
            b[k] = torch.randn(tuple(feats[k].shape), generator=g)
        return to_policy_keys(b, img_keys)

    def batchify(b):
        out = {}
        for k, v in b.items():
            out[k] = v.unsqueeze(0).to(dev) if torch.is_tensor(v) else v
        return out

    def step():
        x = pre(batchify(sample()))
        x = {k: (v.to(dtype) if torch.is_tensor(v) and v.is_floating_point() else v) for k, v in x.items()}
        with torch.inference_mode(), torch.autocast(dev.type, dtype=dtype, enabled=dtype != torch.float32):   # INC-20261203-16
            act = policy.select_action(x)
        return post(act)

    def sync():
        if dev.type == "cuda":
            torch.cuda.synchronize()

    if dev.type == "cuda":
        torch.cuda.reset_peak_memory_stats()
    for _ in range(a.warmup):
        policy.reset(); step(); sync()
    full = []
    for _ in range(a.n):
        policy.reset()
        sync(); t0 = time.perf_counter()
        act = step(); sync()
        full.append((time.perf_counter() - t0) * 1000.0)
    step_hz = None
    if a.steps:
        policy.reset(); sync(); t0 = time.perf_counter()
        for _ in range(a.steps):
            step()
        sync()
        step_hz = a.steps / (time.perf_counter() - t0)
    res = {
        "checkpoint": a.checkpoint, "device": a.device, "dtype": a.dtype, "torch": torch.__version__,
        "gpu": torch.cuda.get_device_name(0) if dev.type == "cuda" else None,
        "params_m": round(sum(p.numel() for p in policy.parameters()) / 1e6, 1),
        "cameras_used": use_imgs, "cameras_in_checkpoint": img_keys, "state": {k: list(feats[k].shape) for k in state_keys},
        "chunk_size": getattr(policy.config, "chunk_size", None), "n_action_steps": getattr(policy.config, "n_action_steps", None),
        "action_shape": list(act.shape) if hasattr(act, "shape") else None,
        "load_s": round(load_s, 1), "n": a.n,
        "full_ms": {"median": round(statistics.median(full), 2), "p95": round(percentile(full, 0.95), 2),
                    "max": round(max(full), 2), "mean": round(statistics.fmean(full), 2)} if full else None,
        "step_hz": round(step_hz, 1) if step_hz else None,
        "torch_peak_mib": round(torch.cuda.max_memory_allocated() / 2**20) if dev.type == "cuda" else None,
    }
    with open(a.out, "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
