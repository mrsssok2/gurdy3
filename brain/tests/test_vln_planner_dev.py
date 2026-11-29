"""scripts/vln_planner_dev.sh (VLN step 1, offline DEV): the DRY path runs the keyword parser + the summary, no lock, no Ollama."""
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_dry_run_writes_the_summary(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GPU_LOCK")}
    env.update({"DRY_RUN": "1", "OUT": str(tmp_path), "GPU_LOCK": str(tmp_path / "lock")})
    r = subprocess.run([str(ROOT / "scripts/vln_planner_dev.sh")], cwd=ROOT, env=env, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-1500:]
    md = (tmp_path / "summary.md").read_text()
    assert "| keyword | 46/46 |" in md and "TUNED on this DEV set" in md
    assert "gpu_lock" not in (tmp_path / "run.log").read_text()
