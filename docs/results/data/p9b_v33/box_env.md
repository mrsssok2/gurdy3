# det_v33_s training environment (Vast, 2026-12-01)

Box (from the run's probe.log, verbatim): `Ultralytics 8.3.40 🚀 Python-3.12.16 torch-2.5.1+cu124 CUDA:0 (NVIDIA GeForce RTX 4090, 24083MiB)`

* torch 2.5.1+cu124 was installed BY HAND (the Vast template had no torch); ultralytics 8.3.40 by `p9b_v33_vast.sh box`.
* 40 epochs, ~25 min (results.csv time column: 1428 s at epoch 40); the box was destroyed after the run.

Difference from the laptop's training image (docker/vision/Dockerfile: `FROM pytorch/pytorch:2.5.1-cuda12.1-cudnn9-runtime`,
ultralytics 8.3.40), where det_v32_s and every earlier detector was trained:

| | laptop image (det_v32_s) | Vast box (det_v33_s) |
|---|---|---|
| torch | 2.5.1 | 2.5.1 |
| CUDA build | 12.1 | 12.4 (cu124) |
| GPU | RTX 4050 Laptop 6 GB | RTX 4090 24 GB |
| ultralytics | 8.3.40 | 8.3.40 |

Same torch and Ultralytics versions; only the CUDA build and the GPU differ (batch 32 on both). Not expected to matter for the
comparison, not measured. From now on `box` installs torch 2.5.1 / torchvision 0.20.1 (cu124 wheels) itself when missing and writes
the versions to torch_version.txt.
