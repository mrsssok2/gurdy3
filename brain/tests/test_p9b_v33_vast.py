"""scripts/p9b_v33_vast.sh (CLAUDE.md rule 10: YOLO training on Vast only). Host-only checks: no GPU, no Docker, no network."""
import hashlib
import os
import subprocess
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
S = ROOT / "scripts/p9b_v33_vast.sh"
SETS = ["synth_v1", "synth_v2", "synth_v32_body", "synth_v32_wrist", "synth_v33_far", "synth_v3_body", "synth_v3_wrist"]


def run(*args, env=None, cwd=ROOT):
    return subprocess.run(["bash", str(S), *args], capture_output=True, text=True, cwd=cwd, env={**os.environ, **(env or {})})


def test_syntax_main_and_usage():
    subprocess.run(["bash", "-n", str(S)], check=True)
    t = S.read_text()
    assert t.rstrip().endswith('main "$@"; exit $?') and os.access(S, os.X_OK)
    assert run().returncode == 2 and run("train").returncode == 2
    assert "blind" not in t and "heldout" not in t


def _fake_datasets(tmp):
    d = tmp / "datasets"
    for s in SETS:
        for sub in ("images/train", "images/val", "images/test", "labels/train", "labels/val", "labels/test", "meta/test", "depth/test",
                    "depth/train", "worlds"):
            (d / s / sub).mkdir(parents=True)
            (d / s / sub / "x.txt").write_text(s + sub)
        (d / s / "dataset.yaml").write_text("path: /home/ubuntu/gurdy2/datasets/" + s + "\n")
        (d / s / "classes.json").write_text("[]")
    base = tmp / "best.pt"
    base.write_bytes(b"weights")
    return d, base


def test_pack_on_a_fake_tree(tmp_path):
    d, base = _fake_datasets(tmp_path)
    out = tmp_path / "out"
    r = run("pack", str(out), env={"DATASETS_ROOT": str(d), "BASE_PT": str(base), "ALLOW_DIRTY": "1"})
    assert r.returncode == 0, r.stdout + r.stderr
    assert subprocess.run(["sha256sum", "-c", "p9b_v33_MANIFEST.sha256"], cwd=out, capture_output=True).returncode == 0
    names = tarfile.open(out / "p9b_v33_data.tar").getnames()
    assert "synth_v33_far/images/train/x.txt" in names and "synth_v33_far/depth/test/x.txt" in names
    assert not any("/worlds" in n or "depth/train" in n for n in names)               # only what training + eval read
    assert "synth_v3_body/images/test/x.txt" in names and "synth_v3_body/images/train/x.txt" not in names
    assert tarfile.open(out / "p9b_v33_base.tar").getnames() == ["base/det_v32_s_best.pt"]
    code = tarfile.open(out / "p9b_v33_code.tar").getnames()
    assert "vision/train_guard.py" in code and "scripts/p9b_v33_decide.py" in code
    assert "box 2:" in r.stdout and "<PRICE_PER_H>" in r.stdout


def test_unpack_refuses_wrong_sha_and_foreign_paths(tmp_path):
    good = tmp_path / "good.tar"
    f = tmp_path / "docs/results/phase9b_v33_eval_synth_v1.md"
    f.parent.mkdir(parents=True)
    f.write_text("x")
    with tarfile.open(good, "w") as t:
        t.add(f, arcname="docs/results/phase9b_v33_eval_synth_v1.md")
    r = run("unpack", str(good), "0" * 64)
    assert r.returncode == 1 and "MISMATCH" in r.stdout
    bad = tmp_path / "bad.tar"
    with tarfile.open(bad, "w") as t:
        t.add(f, arcname="brain/agent/graph.py")
    sha = hashlib.sha256(bad.read_bytes()).hexdigest()
    r = run("unpack", str(bad), sha)
    assert r.returncode == 1 and "unexpected paths" in r.stdout
    assert (ROOT / "brain/agent/graph.py").stat().st_size > 1000                       # untouched


@pytest.mark.parametrize("stage", ["box"])
def test_box_needs_a_manifest(tmp_path, stage):
    r = run(stage, str(tmp_path))
    assert r.returncode == 1 and "manifest check FAILED" in r.stdout
