"""scripts/vla_vast.sh: pack from fake recorded episodes (success + training seed only), manifest + sha256, box flow strings."""
import hashlib
import os
import subprocess
import sys
import tarfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
S = ROOT / "scripts/vla_vast.sh"
sys.path.insert(0, str(ROOT / "gurdy_core"))
from gurdy_core import demo_recorder as R  # noqa: E402


def _ep(root, i, outcome, seed=1):
    w = R.EpisodeWriter(root, i, {"object": f"o{i}", "class": "can", "instruction": "pick up the can", "plan_seed": seed},
                        encode=lambda rgb: b"jpg")
    for k in range(12):
        w.add(k * 0.1, [0] * 5, [0.02, 0.02], [0.1] * 5, 3.0, np.zeros((2, 2, 3), np.uint8), np.zeros((2, 2, 3), np.uint8))
    w.close({"outcome": outcome})


def test_pack(tmp_path):
    d = tmp_path / "datasets"
    for i in range(6):
        _ep(d / "vla_demos_v1" / "chunk_1", i, "success")
    _ep(d / "vla_demos_v1" / "chunk_1", 6, "slipped")
    _ep(d / "vla_smoke_1202" / "chunk_9000", 7, "success", seed=9000)
    _ep(d / "vla_smoke_1202" / "chunk_9000", 8, "success", seed=10001)          # held-out seed range: never packed
    out = tmp_path / "out"
    r = subprocess.run(["bash", str(S), "pack", str(d / "vla_demos_v1"), str(d / "vla_smoke_1202")], cwd=ROOT,
                       capture_output=True, text=True, env={**os.environ, "VLA_OUT": str(out)})
    assert r.returncode == 0, r.stdout + r.stderr
    up = out / "vla_v1_upload.tar"
    assert (out / "vla_v1_upload.tar.sha256").read_text().split()[0] == hashlib.sha256(up.read_bytes()).hexdigest()
    with tarfile.open(up) as t:
        names = set(t.getnames())
        assert {"vla_v1_MANIFEST.sha256", "vla_v1_code.tar", "vla_v1_data.tar", "vla_v1_train.txt", "vla_v1_val.txt"} <= names
        t.extractall(tmp_path / "box", filter="data")
    with tarfile.open(tmp_path / "box" / "vla_v1_data.tar") as t:
        eps = {"/".join(n.split("/")[:3]) for n in t.getnames() if n.count("/") >= 2}
    assert len(eps) == 7 and not any("0006_o6" in e or "0008_o8" in e for e in eps)
    lists = (tmp_path / "box/vla_v1_train.txt").read_text().split() + (tmp_path / "box/vla_v1_val.txt").read_text().split()
    assert sorted(lists) == sorted(eps)
    assert "gdown FILE_ID" in r.stdout and "sha256sum -c -" in r.stdout


def test_box_flow_strings():
    t = S.read_text()
    b = t[t.index("box)"):t.index("unpack)")]
    order = ["sha256sum -c vla_v1_MANIFEST.sha256", "nvidia-smi", "-ge 550", "-ge 20000", "torch.cuda.is_available()",
             "2) convert", "3) probe", "[y/N]", "4) train", "vla_v1_results.tar", "sha256sum vla_v1_results.tar"]
    idx = [b.index(x) for x in order]
    assert idx == sorted(idx)
    assert "lerobot[smolvla]==${LEROBOT_VERSION:-0.4.2}" in b and "--policy.push_to_hub=false" in b
    assert '[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }' in t and os.access(S, os.X_OK)
