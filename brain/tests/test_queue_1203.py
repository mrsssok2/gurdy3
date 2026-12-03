"""queue_1203.sh: VLN 13-14 offline check under the lock (released after), then the VLA check (waits for image + weights); body in main();
stops only the Ollama PID it started."""
from pathlib import Path

S = (Path(__file__).resolve().parents[2] / "scripts/queue_1203.sh").read_text()


def test_order_and_safety():
    body = S[S.index("\nmain() {"):]
    assert body.index("gpu_lock_acquire \"gurdy3:vln_fix1314_offline\"") < body.index("gpu_lock_release") < body.index("scripts/vla_infer_check.sh run")
    assert body.index("yield_wait log; wait_quiet log") < body.index("gpu_lock_acquire")
    assert "pkill" not in S and "killall" not in S and 'kill "$OPID"' in S and "ollama serve' && kill" in S
    for s in ("vln_regression_v1", "vln_regression_v2", "vln_regression_v3", "--no-fallback", "nav_lexicon_v3", "avoid_quantifier"):
        assert s in body
    assert S.rstrip().endswith('[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }')
