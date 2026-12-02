"""Phase 9b v3.4 (far mini cones, 2x input): pre-registered decision rule (scripts/p9b_v34_decide.py), latency bench parsing,
box script structure. CPU only, no Docker, no GPU."""
import importlib.util
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("p9b_v34_decide", ROOT / "scripts/p9b_v34_decide.py")
D = importlib.util.module_from_spec(spec)
spec.loader.exec_module(D)
S = ROOT / "scripts/p9b_v34_vast.sh"

OK = {"det_v34_s": True}
LAT = {"provider": "CUDAExecutionProvider", "median_ms": 12.0, "p95_ms": 15.0, "input_hw": [512, 640]}


def r(x):
    return {"recall_all": x}


def test_switch_only_when_all_hold():
    assert D.decide(OK, r(0.85), r(0.744), r(0.80), r(0.80), True, LAT)["switch"] is True
    assert D.decide(OK, r(0.84), r(0.744), r(0.80), r(0.80), True, LAT)["switch"] is False          # far gain < 0.10
    assert D.decide(OK, r(0.85), r(0.744), r(0.77), r(0.80), True, LAT)["switch"] is False          # coloured drop > 0.02
    assert D.decide({"det_v34_s": False}, r(0.9), r(0.7), r(0.8), r(0.8), True, LAT)["switch"] is False
    assert D.decide(OK, r(0.9), r(0.7), r(0.8), r(0.8), False, LAT)["switch"] is False              # no ONNX


def test_latency_condition_and_missing_data_never_switches():
    good = (OK, r(0.9), r(0.7), r(0.8), r(0.8), True)
    assert D.decide(*good, {**LAT, "median_ms": 26.0})["switch"] is False
    assert D.decide(*good, {**LAT, "p95_ms": 41.0})["switch"] is False
    assert D.decide(*good, {**LAT, "provider": "CPUExecutionProvider"})["switch"] is False          # silent CPU fallback
    assert D.decide(*good, {})["switch"] is False
    assert D.decide(OK, {}, r(0.7), r(0.8), r(0.8), True, LAT)["switch"] is False
    d = D.decide(*good, {})
    assert d["model"] == "det_v32_s" and any("latency" in w for w in d["why_not"])


def test_rule_constants_fixed_before_the_run():
    assert (D.FAR_GAIN, D.COL_DROP, D.MAX_MEDIAN_MS, D.MAX_P95_MS) == (0.10, 0.02, 25.0, 40.0)
    assert (D.NEW, D.OLD) == ("det_v34_s", "det_v32_s")


def test_apply_edits_only_on_switch(tmp_path):
    node = tmp_path / "detector_node.py"
    node.write_text('x = 1\nDEFAULT_MODEL = "det_v32_s.onnx"  # old\n')
    assert D.apply("det_v32_s", node) is False and "det_v32_s.onnx" in node.read_text()
    assert D.apply("det_v34_s", node) is True and 'DEFAULT_MODEL = "det_v34_s.onnx"' in node.read_text()


def test_box_script_structure():
    subprocess.run(["bash", "-n", str(S)], check=True)
    t = S.read_text()
    assert t.rstrip().endswith('main "$@"; exit $?') and os.access(S, os.X_OK)
    box = t[t.index("\nbox)"):t.index("\nunpack)")]
    order = ["sha256sum -c p9b_v34_MANIFEST.sha256", "nvidia-smi", "torch.cuda.is_available()", "speed probe", "STOP: start the full",
             '--name $NAME --model base/${BASEM}_best.pt --epochs "$EPOCHS"', "p9b_v34_results.tar"]
    pos = [box.index(o) for o in order]
    assert pos == sorted(pos)
    assert 'BASEM=det_v33_s; IMGSZ=640; EHW="512 640"' in t and "base/${BASEM}_best.pt" in box and "synth_v33_far" in box
    assert "driver" in box and "-ge 550" in box
    assert "APPLY" not in box                                           # the box never switches anything


def test_bench_json_shape(tmp_path):
    from vision import bench_onnx
    st = bench_onnx.stats([10.0, 12.0, 11.0, 30.0, 13.0])
    assert st["median_ms"] == 12.0 and st["p95_ms"] >= 13.0 and st["n"] == 5
