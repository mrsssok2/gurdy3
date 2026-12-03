# VLA laptop inference check image (docs/results/vla_infer_check.md): derived ON TOP of gurdy2/vision:cuda (allowed: derived images,
# 2026-11-27 decision), + LeRobot 0.4.2 with the SmolVLA extra (the same version the Vast box trains with: scripts/vla_vast.sh).
# pip resolves torch / torchvision to LeRobot's range (torch < 2.8, torchvision >= 0.21), so torch is upgraded INSIDE this image only.
#   docker build -t gurdy3/vla:cuda docker/vla
FROM gurdy2/vision:cuda
RUN pip install --no-cache-dir --retries 20 --timeout 180 "lerobot[smolvla]==0.4.2" && python -c "import lerobot, torch; print('lerobot', lerobot.__version__, 'torch', torch.__version__)"
ENV HF_HOME=/hf
