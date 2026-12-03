"""INC-20261203-11: after A releases and B acquires, A's leftover holder must NOT delete B's LOCK.info when A exits (that left B
holding the lock while waiting forever for its own info line). Private temp lock only."""
import os
import subprocess
from pathlib import Path

R = Path(__file__).resolve().parents[2]


def test_released_holder_keeps_the_next_holders_info(tmp_path):
    env = {**os.environ, "GPU_LOCK": str(tmp_path / "lk")}
    env.pop("GPU_LOCK_OWNER_PID", None)
    a = subprocess.Popen(["bash", "-c", "source scripts/gpu_lock.sh; gpu_lock_acquire testA; gpu_lock_release; sleep 2"], cwd=R, env=env,
                         stderr=subprocess.DEVNULL)
    import time
    time.sleep(1.0)
    b = subprocess.Popen(["bash", "-c", "source scripts/gpu_lock.sh; gpu_lock_acquire testB 10 && sleep 4"], cwd=R, env=env,
                         stderr=subprocess.DEVNULL)
    a.wait(timeout=20)
    time.sleep(2.0)                                               # A's leftover tail notices A's exit within ~1 s
    info = (tmp_path / "lk.info").read_text() if (tmp_path / "lk.info").exists() else ""
    b.wait(timeout=20)
    assert "owner=testB" in info
