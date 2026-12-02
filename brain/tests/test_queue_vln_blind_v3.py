"""scripts/queue_vln_blind_v3.sh: clock rule (end by 06:45 IST, else not before 11:00 IST) + suite sha check. No Gazebo, no wait."""
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
S = ROOT / "scripts/queue_vln_blind_v3.sh"


def decide(now, latest=100, morning=200):
    r = subprocess.run(["bash", "-c", f'source "{S}"; decide {now} {latest} {morning}'], capture_output=True, text=True)
    return r.stdout.strip()


def test_decide():
    assert decide(50) == "run" and decide(100) == "run"
    assert decide(101) == "wait_morning" and decide(199) == "wait_morning"
    assert decide(200) == "run_morning"


def test_dry_run_decisions_and_command(tmp_path):
    def dry(now):
        env = {**os.environ, "DRY_RUN": "1", "NOW_UTC": now, "OUT": str(tmp_path)}
        return subprocess.run(["bash", str(S)], capture_output=True, text=True, cwd=ROOT, env=env)
    if not (ROOT / "brain/eval/blind/vln_blind_v3.yaml").exists():
        return                                                        # CI: the suite is not in every checkout
    r = dry("2026-12-02 22:00")
    assert r.returncode == 0 and "suite sha256 OK" in r.stdout and "decision run;" in r.stdout
    assert "CONFIG=v2 QUIET_S=0 scripts/vln_blind_run.sh brain/eval/blind/vln_blind_v3.yaml vln_blind_v3" in r.stdout
    assert "decision wait_morning" in dry("2026-12-02 22:31").stdout
    assert "decision run_morning" in dry("2026-12-03 05:30").stdout


def test_never_opens_the_suite_and_body_in_main():
    t = S.read_text()
    assert "cat " not in t and "yaml.safe_load" not in t and "head " not in t
    assert 'main "$@"' in t and os.access(S, os.X_OK)
