"""Phase 9b v3.3 (far mini cones): decision rule + night-script dry structure. CPU only, no Docker."""
import importlib.util
import os
import subprocess

import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("p9b_v33_decide", ROOT / "scripts/p9b_v33_decide.py")
D = importlib.util.module_from_spec(spec)
spec.loader.exec_module(D)

OK = {"det_v33_s": True}


def r(x):
    return {"recall_all": x}


def test_switch_only_when_all_hold():
    assert D.decide(OK, r(0.70), r(0.55), r(0.80), r(0.80), True)["switch"]
    assert D.decide(OK, r(0.64), r(0.55), r(0.80), r(0.80), True)["model"] == "det_v32_s"       # far gain 0.10 not reached
    assert not D.decide(OK, r(0.70), r(0.55), r(0.77), r(0.80), True)["switch"]                 # coloured regression > 0.02
    assert not D.decide({}, r(0.70), r(0.55), r(0.80), r(0.80), True)["switch"]                 # acceptance missing
    assert not D.decide(OK, r(0.70), r(0.55), r(0.80), r(0.80), False)["switch"]                # no onnx
    assert not D.decide(OK, {}, r(0.55), r(0.80), r(0.80), True)["switch"]                      # missing data never switches


def test_apply_edits_only_on_switch(tmp_path):
    node = tmp_path / "detector_node.py"
    node.write_text('x = 1\nDEFAULT_MODEL = "det_v32_s.onnx"  # old\ny = 2\n')
    assert not D.apply("det_v32_s", node) and "det_v32_s.onnx" in node.read_text()
    assert D.apply("det_v33_s", node)
    t = node.read_text()
    assert 'DEFAULT_MODEL = "det_v33_s.onnx"' in t and "rollback: model:=det_v32_s.onnx" in t and t.startswith("x = 1\n")


def test_night_script_syntax_lock_gate_and_main():
    p = ROOT / "scripts/p9b_v33_night.sh"
    s = p.read_text()
    subprocess.run(["bash", "-n", str(p)], check=True)
    assert "wait_quiet" in s and "gpu_lock_acquire" in s and s.rstrip().endswith('main "$@"; exit $?')
    assert "--profile v3-body-far" in s and "det_v32_s/weights/best.pt" in s
    assert "blind" not in s and "heldout" not in s


@pytest.mark.parametrize("ver", ["v33"])
@pytest.mark.parametrize("apply_env,expect", [(None, False), ("0", False), ("", False), ("no", False), ("1", True)])
def test_decide_applies_only_with_apply_1(tmp_path, ver, apply_env, expect):
    """INC-20261201-12: `${APPLY:+--apply}` passed --apply for ANY non-empty APPLY, so APPLY=0 would have switched the runtime detector."""
    (tmp_path / "scripts").mkdir()
    s = tmp_path / "scripts" / f"p9b_{ver}_night.sh"
    s.write_text((ROOT / "scripts" / f"p9b_{ver}_night.sh").read_text())
    (tmp_path / "scripts" / f"p9b_{ver}_decide.py").write_text("import sys; print('ARGV', sys.argv[1:])\n")
    env = {k: v for k, v in os.environ.items() if k != "APPLY"}
    if apply_env is not None:
        env["APPLY"] = apply_env
    r = subprocess.run(["bash", str(s), "decide"], capture_output=True, text=True, cwd=tmp_path, env=env)
    assert "ARGV" in r.stdout, r.stdout + r.stderr
    assert ("'--apply'" in r.stdout) is expect


def test_no_apply_if_set_expansion_left():
    for s in ("p9b_v32_night.sh", "p9b_v33_night.sh"):
        assert "${APPLY:+" not in (ROOT / "scripts" / s).read_text()
