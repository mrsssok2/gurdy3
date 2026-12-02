"""queue_needed_scans_c.sh: start window + end guard (user 2026-12-02: Dec 3 17:00-22:00 IST). No Gazebo."""
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
S = ROOT / "scripts/queue_needed_scans_c.sh"


def fits(now, end, est):
    return subprocess.run(["bash", "-c", f'source "{S}"; round_fits {now} {end} {est}']).returncode == 0


def test_round_fits():
    assert fits(0, 3000, 3000) and not fits(1, 3000, 3000)
    assert fits(10 ** 9, 0, 3000)                       # end 0 = no limit (old behaviour)


def test_dry_run_prints_window(tmp_path):
    env = {**os.environ, "DRY_RUN": "1", "OUT": str(tmp_path), "NOT_BEFORE_UTC": "2026-12-03 11:30", "NOT_AFTER_UTC": "2026-12-03 16:30"}
    r = subprocess.run(["bash", str(S)], capture_output=True, text=True, cwd=ROOT, env=env)
    assert r.returncode == 0 and "not before 2026-12-03 11:30 UTC" in r.stdout and "must end by 2026-12-03 16:30 UTC" in r.stdout
    assert r.stdout.count("would:") == 4


def test_body_in_main():
    t = S.read_text()
    assert '[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }' in t and "pkill" not in t
