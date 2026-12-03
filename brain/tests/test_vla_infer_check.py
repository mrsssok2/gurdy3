"""VLA laptop inference check: verdict from files alone (scripts/vla_infer_verdict.py), missing data = FAIL; runner dry run."""
import importlib.util
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("vla_infer_verdict", ROOT / "scripts/vla_infer_verdict.py")
V = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V)


def _run(tmp, p95=60.0, mem=4800, alive="yes", fp32=True):
    (tmp / "bf16.json").write_text(json.dumps({"full_ms": {"p95": p95, "median": p95 - 10}, "step_hz": 300.0}))
    if fp32:
        (tmp / "fp32.json").write_text(json.dumps({"full_ms": {"p95": 150.0}, "step_hz": 100.0}))
    (tmp / "phases.txt").write_text("baseline 100 160\nbf16 200 300\nfp32 310 400\n")
    rows = [f"{t},{3400}" for t in range(100, 161)] + [f"{t},{mem}" for t in range(200, 301)] + [f"{t},{6000}" for t in range(310, 401)]
    (tmp / "gpu_mem.csv").write_text("\n".join(rows) + "\n")
    if alive is not None:
        (tmp / "stack_alive.txt").write_text(alive + "\n")
    return V.verdict(tmp)


def test_pass_and_fp32_never_decides(tmp_path):
    v = _run(tmp_path)
    assert v["pass"] is True and v["peak_gpu_mib"] == 4800 and v["baseline_gpu_mib"] == 3400
    assert v["fp32_info"]["peak_gpu_mib"] == 6000                     # fp32 over budget: information only


def test_each_rule_fails(tmp_path):
    for kw, msg in [({"p95": 100.5}, "p95"), ({"mem": 5121}, "GPU memory"), ({"alive": "no"}, "runtime set"), ({"alive": None}, "runtime set")]:
        d = tmp_path / f"case{len(list(tmp_path.iterdir()))}"
        d.mkdir(parents=True)
        v = _run(d, **kw)
        assert v["pass"] is False and any(msg in w for w in v["why_not"]), (kw, v)
    assert V.verdict(tmp_path / "nothing_here")["pass"] is False      # missing data = FAIL


def test_limits_fixed_before_the_run():
    assert V.MAX_FULL_P95_MS == 100.0 and V.MAX_GPU_MIB == 5120
    doc = (ROOT / "docs/results/vla_infer_check.md").read_text()
    assert "p95 <= 100 ms" in doc and "5120 MiB" in doc


def test_runner_dry_run_starts_nothing():
    r = subprocess.run(["bash", str(ROOT / "scripts/vla_infer_check.sh"), "run"], env={**os.environ, "DRY_RUN": "1"},
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and "dry run" in r.stdout and "gpu_lock_acquire" in r.stdout
    body = (ROOT / "scripts/vla_infer_check.sh").read_text()
    assert "\nmain() {" in body and 'kill -INT "$stack"' in body and "pkill" not in body and "killall" not in body


def test_infer_check_and_box_use_the_camera_map():
    from pathlib import Path
    r = Path(__file__).resolve().parents[2]
    assert "to_policy_keys(b, img_keys)" in (r / "scripts/vla_infer_check.py").read_text()
    v = (r / "scripts/vla_vast.sh").read_text()
    assert "rename_map_json" in v and 'RM=(--rename_map="$RMAP")' in v


def test_stack_stop_cannot_hang():
    from pathlib import Path
    s = (Path(__file__).resolve().parents[2] / "scripts/vla_infer_check.sh").read_text()
    assert "docker rm -f gurdy3_agent" in s and "[ $w -lt 60 ]" in s
