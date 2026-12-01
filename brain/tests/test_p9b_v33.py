"""Phase 9b v3.3 (far mini cones): decision rule + night-script dry structure. CPU only, no Docker."""
import importlib.util
import subprocess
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
