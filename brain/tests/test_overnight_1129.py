"""DRY_RUN tests of scripts/overnight_1129.sh (stubs: scripts/lib_overnight_1129_dryrun.sh; no lock, no Docker, CPU only)."""
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def run(tmp_path, **env):
    out = tmp_path / "out"
    e = {**os.environ, "DRY_RUN": "1", **{k: str(v) for k, v in env.items()}}
    p = subprocess.run(["bash", str(ROOT / "scripts/overnight_1129.sh"), "--out", str(out)], cwd=ROOT, env=e,
                       capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stdout[-2000:] + p.stderr[-2000:]
    ev = [json.loads(x) for x in (out / "events.jsonl").read_text().splitlines()]
    return out, ev, (out / "summary.md").read_text(), (out / "run.log").read_text()


def ends(ev, b):
    return [e for e in ev if e["type"] == "block_end" and e["block"] == b]


def test_full_flow_order_and_unload_and_summary(tmp_path):
    out, ev, md, log = run(tmp_path)
    assert [e["block"] for e in ev if e["type"] == "block_start"] == ["fetch", "vln", "vlm"]
    assert all(len(ends(ev, b)) == 1 and ends(ev, b)[0]["rc"] == "0" for b in ("fetch", "vln", "vlm"))
    assert next(e for e in ev if e["type"] == "ollama_unloaded")["still_loaded"] == ""
    ids = [json.loads(x)["id"] for x in (out / "fetch/fetch/tries.jsonl").read_text().splitlines()]
    assert ids == "mini_toolbox_1 mini_toolbox_2 mini_toolbox_3 mini_cone_1 mini_cone_2 mini_cone_3".split()
    for h in ("## a) Fetch retest", "## b) VLN Gazebo dev run", "## c) VLM GPU eval", "no model loaded", "| mini_cone_3 |"):
        assert h in md, h
    assert "gpu_lock" not in log and "monitor: pid" not in log            # DRY: no lock, no monitor
    body = (ROOT / "scripts/overnight_1129.sh").read_text()
    assert not any(t in body for t in ("vision/train.py", "p9b_", "rl/train", "brain_train", "sft"))   # NO training of any kind


def test_a_block_is_skipped_after_3_failed_starts_and_the_next_still_runs(tmp_path):
    out, ev, md, log = run(tmp_path, DRY_FAIL="vln:3")
    assert len(ends(ev, "vln")) == 3 and all(e["rc"] != "0" for e in ends(ev, "vln"))
    assert any(e["type"] == "block_skip" and e["block"] == "vln" and e["reason"] == "3 failed starts" for e in ev)
    assert len(ends(ev, "vlm")) == 1 and "SKIPPED: 3 failed starts" in md


def test_a_failed_start_is_retried(tmp_path):
    out, ev, md, log = run(tmp_path, DRY_FAIL="vlm:1")
    assert [e["rc"] for e in ends(ev, "vlm")] == ["1", "0"]
    assert not any(e["type"] == "block_skip" for e in ev)


def test_deadline_skips_a_block_that_does_not_fit_and_shrinks_budgets(tmp_path):
    # 3 h limit, every block run takes 150 min on the fake clock: fetch gets the 170 min left (< its 200 worst), then only
    # 20 min are left -> VLN (typical 60) is skipped, VLM (typical 20) still runs with what is left
    out, ev, md, log = run(tmp_path, DEADLINE_H=3, DRY_BLOCK_MIN=150)
    assert (out / "fetch/budget.txt").read_text().strip() == f"budget={170 * 60}"
    assert any(e["type"] == "block_skip" and e["block"] == "vln" and e["reason"] == "deadline" for e in ev)
    assert len(ends(ev, "vlm")) == 1 and "fetch: only 170 min left" in log


def test_a_model_left_loaded_is_reported(tmp_path):
    out, ev, md, log = run(tmp_path, DRY_LEFT_LOADED="moondream")
    assert "Ollama after the final unload: moondream" in md


def test_real_runners_use_the_agreed_settings():
    src = (ROOT / "scripts/overnight_1129.sh").read_text()
    fetch = src[src.index("run_fetch() {"):src.index("run_vln() {")]
    assert 'SKIP_CONE=1' in fetch and 'NO_COMMIT=1' in fetch and 'GT_TRACK=1' in fetch and 'SYSMON=0' in fetch
    assert 'scripts/overnight_1128.sh --out "$OUT/fetch"' in fetch and "--signal=INT" in fetch
    vln = src[src.index("run_vln() {"):src.index("run_vlm() {")]
    assert 'MODEL=keyword' in vln and "scripts/vln_dev_run.sh" in vln and "docker rm -f gurdy3_vln_eval" in vln
    vlm = src[src.index("run_vlm() {"):src.index("ollama_unload_all() {")]
    assert 'PULL="${VLM_PULL:-0}"' in vlm and "scripts/vlm_eval.sh" in vlm
    assert src.index('block vlm') < src.index("still=$(ollama_unload_all)")          # unload after the last block
    assert 'gpu_lock_acquire "gurdy3:$(basename "$0")"' in src                          # one lock for the batch
