"""scripts/lib_wait_quiet.sh + scripts/queue_1130.sh (2026-11-30): a Gazebo run starts only when the shared GPU lock is free AND
the 1-min load average has stayed < 8 for 5 min (other projects' CPU jobs slowed the sim to 0.19 x: INC-20261130-01)."""
import os
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _env(tmp_path, **kw):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GPU_LOCK")}
    env.update({"GPU_LOCK": str(tmp_path / "lock"), "LOADAVG_FILE": str(tmp_path / "loadavg"), "POLL_S": "0.1",
                "LOG_EVERY_S": "0", **{k: str(v) for k, v in kw.items()}})
    return env


def _wait(tmp_path, **kw):
    return subprocess.Popen(["bash", "-c", "source scripts/lib_wait_quiet.sh; wait_quiet echo"], cwd=ROOT, env=_env(tmp_path, **kw),
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def test_waits_while_the_load_is_high_and_needs_a_quiet_window(tmp_path):
    la = tmp_path / "loadavg"
    la.write_text("31.6 25.0 20.0 2/700 1\n")
    p = _wait(tmp_path, QUIET_S=2)
    time.sleep(1.5)
    assert p.poll() is None                                           # load 31.6: still waiting
    la.write_text("7.9 9.0 12.0 2/700 1\n")
    t0 = time.time()
    out, _ = p.communicate(timeout=20)
    assert p.returncode == 0 and time.time() - t0 >= 1.0               # the quiet window (whole seconds) must pass first
    assert "waiting: load1 31.6 >= 8" in out and "starting" in out


def test_a_load_spike_restarts_the_quiet_window(tmp_path):
    la = tmp_path / "loadavg"
    la.write_text("2.0 2.0 2.0 1/700 1\n")
    p = _wait(tmp_path, QUIET_S=3)
    time.sleep(1.0)
    la.write_text("9.0 2.0 2.0 1/700 1\n")                             # spike
    time.sleep(0.5)
    la.write_text("2.0 2.0 2.0 1/700 1\n")
    t0 = time.time()
    out, _ = p.communicate(timeout=20)
    assert p.returncode == 0 and time.time() - t0 >= 2.0 and out.count("quiet: lock free") == 2


def test_waits_while_the_gpu_lock_is_held_even_when_quiet(tmp_path):
    (tmp_path / "loadavg").write_text("0.5 0.5 0.5 1/700 1\n")
    holder = subprocess.Popen(["scripts/gpu_lock.sh", "run", "other:job", "--", "sleep", "2"], cwd=ROOT, env=_env(tmp_path),
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)
    t0 = time.time()
    p = _wait(tmp_path, QUIET_S=0)
    holder.wait(timeout=10)            # reap it: a zombie still counts as alive for the lock's `tail --pid`
    out, _ = p.communicate(timeout=30)
    assert p.returncode == 0 and "waiting: GPU lock held by other:job" in out and time.time() - t0 >= 1.0


def test_queue_runs_vln_first_then_the_mini_cone_retest(tmp_path):
    (tmp_path / "loadavg").write_text("1.0 1.0 1.0 1/700 1\n")
    r = subprocess.run(["scripts/queue_1130.sh"], cwd=ROOT, env=_env(tmp_path, DRY_RUN=1, QUIET_S=0, OUT=tmp_path / "q"),
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    log = (tmp_path / "q/queue.log").read_text()
    i, j = log.index("would run vln: env MODEL=gurdy-sft-400 REPAIR_FINAL_PASS=1 scripts/vln_dev_run.sh"), \
        log.index("would run retest: env IDS=mini_cone_3 ROUNDS=1 RETEST_NAME=retest_1130b scripts/queue_1129_retest.sh")
    assert i < j and log.count("starting") == 2                          # the gate is checked before EACH run
