"""scripts/vla_record_night.sh + grasp_test.py recording flags: structure, the 06:45 IST clock rule, defaults unchanged. No Gazebo."""
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
S = ROOT / "scripts/vla_record_night.sh"
G = ROOT / "scripts/grasp_test.py"


def fits(now, end, n, est, startup):
    return subprocess.run(["bash", "-c", f'source "{S}"; fits {now} {end} {n} {est} {startup}']).returncode == 0


def test_fits_rule():
    assert fits(0, 300 + 50 * 75 + 900, 50, 75, 300)
    assert not fits(1, 300 + 50 * 75 + 900, 50, 75, 300)


def test_dry_run_end_is_0645_ist(tmp_path):
    env = {**os.environ, "DRY_RUN": "1", "NOW_UTC": "2026-12-03 16:30", "OUT_ROOT": str(tmp_path / "d"), "LOG_DIR": str(tmp_path / "l")}
    r = subprocess.run(["bash", str(S)], capture_output=True, text=True, cwd=ROOT, env=env)
    assert r.returncode == 0 and "end 2026-12-04 01:15:00 UTC (06:45 IST)" in r.stdout and "chunk 1 fits now" in r.stdout
    env["NOW_UTC"] = "2026-12-04 00:30"
    r = subprocess.run(["bash", str(S)], capture_output=True, text=True, cwd=ROOT, env=env)
    assert "does NOT fit" in r.stdout


def test_structure_lock_gate_main():
    t = S.read_text()
    assert os.access(S, os.X_OK) and 'main "$@"' in t
    assert "wait_quiet log" in t and "yield_wait log" in t and "scripts/grasp_test.sh" in t      # grasp_test.sh takes the lock
    assert "pkill" not in t and "killall" not in t


def test_grasp_test_flags_default_off():
    t = G.read_text()
    for flag, default in (('"--record", default=""', ""), ('"--plan-seed", type=int, default=-1', ""), ('"--deadline-utc", default=""', "")):
        assert flag in t
    assert "else [(c, k) for c in a.classes for k in range(a.tries)])" in t          # default order unchanged
    assert 'if getattr(a, "record", ""):' in t
