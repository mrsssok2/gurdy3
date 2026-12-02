"""scripts/queue_vla_after_blind_1202.sh (user decision 2026-12-02 ~22:45 IST): after the night chain exits -> ff main to vla-pack
-> re-smoke (same criteria) -> chunks until 06:45 IST only on PASS -> VLA pack -> v3.4 bench (behind everything). No Gazebo."""
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
S = ROOT / "scripts/queue_vla_after_blind_1202.sh"


def test_order_and_gates():
    t = S.read_text()
    assert os.access(S, os.X_OK) and '[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }' in t and "pkill" not in t
    b = t[t.index("main() {"):]
    keys = ['tail --pid="$AFTER_PID"', "git status --porcelain --untracked-files=no", "merge --ff-only vla-pack",
            "TRIES_PER_CLASS=2 SEED0=9001", "scripts/vla_smoke_verdict.py", 'END_UTC="$NIGHT_END_UTC" SEED0=1',
            "scripts/vla_vast.sh pack", "scripts/p9b_v34_vast.sh bench"]
    idx = [b.index(k) for k in keys]
    assert idx == sorted(idx)
    assert 'if [ "$smoke" = PASS ]' in b


def test_dry_run(tmp_path):
    r = subprocess.run(["bash", str(S)], capture_output=True, text=True, cwd=ROOT,
                       env={**os.environ, "DRY_RUN": "1", "LOG_DIR": str(tmp_path), "AFTER_PID": "1"})
    assert r.returncode == 0 and "chunks end 2026-12-03 01:15 UTC" in r.stdout
