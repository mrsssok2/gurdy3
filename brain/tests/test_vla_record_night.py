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


Q = ROOT / "scripts/queue_vla_smoke_night.sh"


def test_smoke_queue_order_and_gate(tmp_path):
    t = Q.read_text()
    assert os.access(Q, os.X_OK) and 'main "$@"' in t and "pkill" not in t
    t = t[t.index("main() {"):]
    i_smoke, i_verdict, i_night = t.index("CHUNKS=1 TRIES_PER_CLASS=2"), t.index("vla_smoke_verdict.py"), t.rindex("scripts/vla_record_night.sh")
    assert i_smoke < i_verdict < i_night and "full night NOT started\"; return 1" in t
    t = Q.read_text()
    assert "2026-12-03 11:30" in t and "2026-12-03 13:30" in t and "2026-12-03 16:30" in t      # 17:00 / 19:00 / 22:00 IST
    r = subprocess.run(["bash", str(Q)], capture_output=True, text=True, cwd=ROOT,
                       env={**os.environ, "DRY_RUN": "1", "LOG_DIR": str(tmp_path)})
    assert r.returncode == 0 and "dry run" in r.stdout


def test_verdict_cli(tmp_path):
    v = subprocess.run(["python3", str(ROOT / "scripts/vla_smoke_verdict.py"), str(tmp_path)], capture_output=True, text=True)
    assert v.returncode == 1 and '"pass": false' in v.stdout                                     # nothing recorded = fail


def test_deadline_arg_has_no_space_and_summary_not_tracked():
    """INC-20261202-04: grasp_test.sh word-splits its args ($RARGS), so a deadline with a space broke the smoke (0 tries);
    INC-20261202-05: its summary line went into a TRACKED file, so blind v3 refused (modified tracked files)."""
    t = S.read_text()
    assert "tryd=$(date -u -d @$(( END - 900 )) '+%Y-%m-%dT%H:%M')" in t
    assert 'GRASP_SUMMARY="$LOGD/grasp_summary.txt"' in t
    g = (ROOT / "scripts/grasp_test.sh").read_text()
    assert "SUMMARY=${GRASP_SUMMARY:-$BASE/summary.txt}" in g                 # default unchanged
    p = (ROOT / "scripts/grasp_test.py").read_text()
    assert 'a.deadline_utc.replace("T", " ")' in p
