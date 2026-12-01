"""CLAUDE.md rule 10: no YOLO training on the laptop (INC-20261201-10)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from train_guard import ENV, is_laptop_gpu, refuse_on_laptop  # noqa: E402


@pytest.mark.parametrize("name", ["NVIDIA GeForce RTX 4050 Laptop GPU", "NVIDIA GeForce RTX 3060 laptop gpu"])
def test_laptop_refused(name):
    assert is_laptop_gpu(name)
    with pytest.raises(SystemExit, match="Vast"):
        refuse_on_laptop(name, env={})


@pytest.mark.parametrize("name", ["NVIDIA GeForce RTX 4090", "NVIDIA A100-SXM4-40GB", "NVIDIA RTX A5000", ""])
def test_other_gpus_allowed(name):
    refuse_on_laptop(name, env={})


def test_explicit_override():
    refuse_on_laptop("NVIDIA GeForce RTX 4050 Laptop GPU", env={ENV: "1"})


def test_both_trainers_call_the_guard():
    root = Path(__file__).resolve().parents[1]
    for f in ("train.py", "resume_train.py"):
        assert "refuse_on_laptop()" in (root / f).read_text(), f
