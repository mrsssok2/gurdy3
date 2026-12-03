"""scripts/gait_vast.sh (faster gait v1 box flow): usage, body in main(), safety checks, no broad kills; unpack refuses bad input."""
import os
import subprocess
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
S = ROOT / "scripts/gait_vast.sh"


def run(*a, cwd=ROOT):
    return subprocess.run(["bash", str(S), *a], capture_output=True, text=True, cwd=cwd, timeout=60)


def test_usage_and_structure():
    r = run()
    assert r.returncode == 2 and "usage" in r.stdout
    body = S.read_text()
    assert "\nmain() {" in body and "pkill" not in body and "killall" not in body
    for step in ("PREFLIGHT FAIL: manifest", "nproc", "STOP: start the full run? [y/N]", "--widen-from", "configs/speed_v1.yaml",
                 "mujoco==3.3.0", "stable-baselines3==2.4.1", "torch==2.5.1"):
        assert step in body, step


def test_unpack_refuses_mismatch_and_foreign_paths(tmp_path):
    t = tmp_path / "r.tar"
    (tmp_path / "evil.txt").write_text("x")
    with tarfile.open(t, "w") as tf:
        tf.add(tmp_path / "evil.txt", arcname="evil.txt")
    assert "MISMATCH" in run("unpack", str(t), "0" * 64, cwd=tmp_path).stdout
    sha = subprocess.run(["sha256sum", str(t)], capture_output=True, text=True).stdout.split()[0]
    os.makedirs(tmp_path / "scripts", exist_ok=True)
    r = subprocess.run(["bash", str(S), "unpack", str(t), sha], capture_output=True, text=True, cwd=tmp_path, timeout=60)
    assert "unexpected paths" in r.stdout and not (tmp_path / "rl").exists()


def test_gait_eval_queue_order():
    q = (ROOT / "scripts/queue_gait_eval.sh").read_text()
    body = q[q.index("\nmain() {"):]
    assert body.index("vla_tonight.done") < body.index("wait_quiet log") < body.index('gpu_lock_acquire "gurdy3:gait_v1_eval"')
    assert body.index("--split validation") < body.index("tools/speed_v1.py select") < body.index("--split heldout")
    assert "--selection-only" in body and "terrain_dr2:latest" in body and "REFUSED: modified tracked files" in body
    assert "pkill" not in q and "killall" not in q
