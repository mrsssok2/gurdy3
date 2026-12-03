"""INC-20261203-04: scripts/ollama_lock_guard.sh unloads 11435 models (keep_alive 0, never kills) unless a gurdy3 job holds the lock."""
from pathlib import Path

S = (Path(__file__).resolve().parents[2] / "scripts/ollama_lock_guard.sh").read_text()


def test_guard():
    assert "\nmain() {" in S and '"keep_alive\\":0' in S and "gurdy3:*) return 0" in S
    body = S[S.index("\nmain() {"):]
    assert "kill" not in body
