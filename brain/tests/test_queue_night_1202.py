"""scripts/queue_night_1202.sh (user re-plan 2026-12-02 20:40 IST): lock free -> VLA smoke -> blind v3 (frozen queue script,
unchanged) -> VLA chunks ONLY on a smoke PASS, all ending by 06:45 IST. No Gazebo."""
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
S = ROOT / "scripts/queue_night_1202.sh"


def run_dry(tmp_path, **kw):
    env = {**os.environ, "DRY_RUN": "1", "LOG_DIR": str(tmp_path), **kw}
    return subprocess.run(["bash", str(S)], capture_output=True, text=True, cwd=ROOT, env=env)


def test_order_and_gates():
    t = S.read_text()
    assert os.access(S, os.X_OK) and '[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }' in t
    assert "pkill" not in t and "killall" not in t
    b = t[t.index("main() {"):]
    i_smoke = b.index("TRIES_PER_CLASS=2 SEED0=9000")
    i_verdict = b.index("scripts/vla_smoke_verdict.py")
    i_blind = b.index("scripts/queue_vln_blind_v3.sh")
    i_night = b.index('END_UTC="$NIGHT_END_UTC"')
    assert i_smoke < i_verdict < i_blind < i_night
    assert 'if [ "$smoke" != PASS ]' in b                                # chunks only after a PASS


def test_dry_run_plan(tmp_path):
    r = run_dry(tmp_path)
    assert r.returncode == 0, r.stderr
    for s in ("smoke must end by 2026-12-02 21:45 UTC", "blind v3 latest start 2026-12-02 22:30 UTC", "chunks end 2026-12-03 01:15 UTC"):
        assert s in r.stdout


def test_blind_is_the_frozen_queue_unchanged():
    t = (ROOT / "scripts/queue_vln_blind_v3.sh").read_text()
    assert "SUITE_SHA=${SUITE_SHA:-4939f32f7dc81111203bc8135f672472d2f6abe4e2f799998e3718c6756ad9ea}" in t or "4939f32f7dc8" in t
    assert "CONFIG=v2" in t
