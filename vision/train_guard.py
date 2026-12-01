"""No YOLO training on the laptop (CLAUDE.md hard rule 10, user 2026-12-01, INC-20261201-10): every sudden shutdown so far happened
during Ultralytics training on the RTX 4050 Laptop GPU. vision/train.py and vision/resume_train.py call refuse_on_laptop() before
training (export-only is fine). The laptop is recognised by its GPU name ("... Laptop GPU"), which is what Docker passes through;
Vast boxes have desktop / server GPUs. Override only on purpose: GURDY_ALLOW_LAPTOP_TRAIN=1."""
from __future__ import annotations

import os

ENV = "GURDY_ALLOW_LAPTOP_TRAIN"


def is_laptop_gpu(name: str | None) -> bool:
    return bool(name) and "laptop" in name.lower()


def gpu_name() -> str:
    try:
        import torch
        return torch.cuda.get_device_name(0) if torch.cuda.is_available() else ""
    except Exception:                                   # noqa: BLE001
        return ""


def refuse_on_laptop(name: str | None = None, env=None) -> None:
    env = os.environ if env is None else env
    name = gpu_name() if name is None else name
    if is_laptop_gpu(name) and env.get(ENV) != "1":
        raise SystemExit(f"refusing to train YOLO on this laptop ({name}): CLAUDE.md rule 10 -- train on Vast "
                         f"(scripts/p9b_v33_vast.sh). Override on purpose only: {ENV}=1")
