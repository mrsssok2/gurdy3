"""scripts/lib_yield.sh (INC-20261201-13): our queues wait until another project's waiting job has run. Host only, no lock."""
import subprocess
import time
from pathlib import Path

LIB = Path(__file__).resolve().parents[2] / "scripts/lib_yield.sh"


def sh(code, **env):
    return subprocess.run(["bash", "-c", f"source {LIB}; {code}"], capture_output=True, text=True, timeout=20,
                          env={"PATH": "/usr/bin:/bin", "YIELD_POLL_S": "0.2", **env})


def test_no_gate_and_dead_pid_pass_at_once():
    assert sh("yield_done").returncode == 0
    assert sh("yield_done", YIELD_PID="999999").returncode == 0


def test_waits_while_pid_alive_until_done_line(tmp_path):
    p = subprocess.Popen(["sleep", "30"])
    try:
        log = tmp_path / "rt.out"
        log.write_text("13:51:00 heldout_v2: git e010e92\n")
        env = dict(YIELD_PID=str(p.pid), YIELD_LOG=str(log), YIELD_LINE="heldout_v2: done")
        assert sh("yield_done", **env).returncode == 1
        w = subprocess.Popen(["bash", "-c", f"source {LIB}; yield_wait echo"], stdout=subprocess.PIPE, text=True,
                             env={"PATH": "/usr/bin:/bin", "YIELD_POLL_S": "0.2", **env})
        time.sleep(1)
        assert w.poll() is None                                          # still yielding
        log.write_text(log.read_text() + "14:30:00 heldout_v2: done\n")
        out, _ = w.communicate(timeout=10)
        assert w.returncode == 0 and "yield: done" in out
        assert p.poll() is None                                          # never signals the job it yields to
    finally:
        p.kill(); p.wait()


def test_pid_exit_releases_without_line(tmp_path):
    p = subprocess.Popen(["sleep", "1"])
    r = subprocess.run(["bash", "-c", f"source {LIB}; yield_wait echo"], capture_output=True, text=True, timeout=10,
                       env={"PATH": "/usr/bin:/bin", "YIELD_POLL_S": "0.2", "YIELD_PID": str(p.pid)})
    p.wait()
    assert r.returncode == 0
