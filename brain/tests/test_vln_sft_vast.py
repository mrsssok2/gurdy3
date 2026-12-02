"""scripts/vln_sft_vast.sh (VLN planner LoRA on Vast, PREPARED, not run). Host-only: no GPU, no Docker, no network, no Ollama."""
import hashlib
import os
import subprocess
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
S = ROOT / "scripts/vln_sft_vast.sh"


def run(*args, env=None):
    return subprocess.run(["bash", str(S), *args], capture_output=True, text=True, cwd=ROOT, env={**os.environ, **(env or {})})


def test_syntax_main_usage_and_no_blind_sets():
    subprocess.run(["bash", "-n", str(S)], check=True)
    t = S.read_text()
    assert t.rstrip().endswith('main "$@"; exit $?') and os.access(S, os.X_OK)
    assert run().returncode == 2
    assert "blind" not in t.replace("never blind", "") and "heldout" not in t
    assert "vln_regression_v1" in t and "vln_regression_v2" in t and "vln_dev" in t


def test_eval_is_cpu_only_and_compares_both_models():
    t = S.read_text()
    ev = t[t.index("\neval)"):]
    assert 'CUDA_VISIBLE_DEVICES=""' in ev and "OLLAMA_LLM_LIBRARY=cpu" in ev and "nice -n 19" in ev
    assert "gpu_lock" not in ev and "docker" not in ev
    assert "for m in gurdy-sft-400 $MODEL_NAME" in ev
    assert 'kill "$OPID"' in ev and "pkill" not in t and "killall" not in t


def test_box_order_and_pins():
    t = S.read_text()
    box = t[t.index("\nbox)"):t.index("\nunpack)")]
    order = ["sha256sum -c ${NAME}_MANIFEST", 'sha256sum -c "$WORK/base_sha256.txt"', "merge_and_unload", "--max-steps 10",
             "STOP: start the full run", "--epochs \"$EPOCHS\"", "llama-quantize"]
    pos = [box.index(o) for o in order]
    assert pos == sorted(pos)
    assert "transformers==4.51.3 peft==0.15.2 accelerate==1.6.0 bitsandbytes==0.45.5" in box   # = docker/brain_train/Dockerfile
    assert 'echo "$LLAMA_SHA  llama.tar.gz" | sha256sum -c -' in box
    df = (ROOT / "docker/brain_train/Dockerfile").read_text()
    assert "transformers==4.51.3 peft==0.15.2 accelerate==1.6.0 bitsandbytes==0.45.5" in df
    assert "TAG=b12494; SHA=b40d84985b98330ca2d51c6eef3ead6e7ec1aae2af97f7452af708e5900e2fcb" in (ROOT / "scripts/build_gguf.sh").read_text()


def test_pack_on_a_fake_tree(tmp_path):
    data = tmp_path / "vln_sft_v1"; data.mkdir()
    for f in ("train.jsonl", "val.jsonl", "gen_meta.json"):
        (data / f).write_text("{}\n")
    sft = tmp_path / "sft_v1"; sft.mkdir()
    (sft / "adapter_model.safetensors").write_bytes(b"w"); (sft / "adapter_config.json").write_text("{}")
    (sft / "state.pt").write_bytes(b"not packed")
    hf = tmp_path / "Qwen3-1.7B"; hf.mkdir()
    for f in ("config.json", "tokenizer.json", "model-00001-of-00002.safetensors", "README.md"):
        (hf / f).write_text(f)
    out = tmp_path / "out"
    r = run("pack", str(out), env={"DATA_DIR": str(data), "SFT_DIR": str(sft), "HF_BASE": str(hf), "ALLOW_DIRTY": "1"})
    assert r.returncode == 0, r.stdout + r.stderr
    assert subprocess.run(["sha256sum", "-c", "vln_sft_v1_upload.tar.sha256"], cwd=out, capture_output=True).returncode == 0
    tarfile.open(out / "vln_sft_v1_upload.tar").extractall(out, filter="data")
    assert subprocess.run(["sha256sum", "-c", "vln_sft_v1_MANIFEST.sha256"], cwd=out, capture_output=True).returncode == 0
    assert sorted(tarfile.open(out / "vln_sft_v1_data.tar").getnames()) == ["data", "data/gen_meta.json", "data/train.jsonl", "data/val.jsonl"]
    assert sorted(tarfile.open(out / "vln_sft_v1_sft400.tar").getnames()) == ["sft400/adapter_config.json", "sft400/adapter_model.safetensors"]
    base = (out / "base_sha256.txt").read_text()
    assert "config.json" in base and "README.md" not in base
    code = tarfile.open(out / "vln_sft_v1_code.tar").getnames()
    assert "brain/train/sft.py" in code and "brain/tools/Modelfile.sft" in code and "scripts/vln_sft_vast.sh" in code
    assert "gdown FILE_ID" in r.stdout and "<PRICE_PER_H>" in r.stdout


def test_pack_refuses_without_data(tmp_path):
    r = run("pack", str(tmp_path / "o"), env={"DATA_DIR": str(tmp_path / "none"), "ALLOW_DIRTY": "1"})
    assert r.returncode == 1 and "vln_pairs.py" in r.stdout


def test_unpack_refuses_wrong_sha_and_foreign_paths(tmp_path):
    f = tmp_path / "x"; f.write_text("x")
    bad = tmp_path / "bad.tar"
    with tarfile.open(bad, "w") as t:
        t.add(f, arcname="brain/agent/graph.py")
    assert "MISMATCH" in run("unpack", str(bad), "0" * 64).stdout
    r = run("unpack", str(bad), hashlib.sha256(bad.read_bytes()).hexdigest())
    assert r.returncode == 1 and "unexpected paths" in r.stdout


def test_box_needs_a_manifest(tmp_path):
    r = run("box", str(tmp_path))
    assert r.returncode == 1 and "manifest check FAILED" in r.stdout


# ---------------------------------------------------------------- VERSION=v2 (docs/results/vln_sft_v2_proposal.md)
def test_v2_profile_settings_and_best_adapter():
    t = S.read_text()
    v2 = t[t.index('if [ "$VERSION" = v2 ]'):t.index("\nelse\n", t.index('if [ "$VERSION" = v2 ]'))]
    for s in ("NAME=vln_sft_v2", "MODEL_NAME=gurdy-vln-v2", "DATA=brain/data/vln_sft_v2", "EPOCHS=${EPOCHS:-1}", "MAXLEN=3328",
              "--early-stop-patience 3", "--lr 1e-4", "ADAPTER_SUB=best"):
        assert s in v2, s
    assert '"$NAME${ADAPTER_SUB:+/$ADAPTER_SUB}"' in t                     # v2 merges runs/vln_sft_v2/best
    assert 'NAME=vln_sft_v1; MODEL_NAME=gurdy-vln-v1; DATA=brain/data/vln_sft_v1; EPOCHS=${EPOCHS:-2}; MAXLEN=1536; MICRO=8' in t


def test_rclone_token_only_in_env_never_written():
    t = S.read_text()
    for line in t.splitlines():
        if "RCLONE_CONFIG_GDRIVE_TOKEN" in line and not line.lstrip().startswith("#"):
            assert ">" not in line.replace("2>/dev/null", "") and "echo" not in line and "tee" not in line, line
    assert "--config /dev/null" in t and "RCLONE_CONFIG_GDRIVE_SCOPE=drive.file" in t and "set +x" in t
    assert "SHA256SUMS" in t and "sha256sum -c" in t[t.index("rclone_upload() {"):]


def test_pack_v2_on_a_fake_tree(tmp_path):
    data = tmp_path / "vln_sft_v2"; data.mkdir()
    for f in ("train.jsonl", "val.jsonl", "gen_meta.json", "system.txt"):
        (data / f).write_text("{}\n")
    sft = tmp_path / "sft_v1"; sft.mkdir()
    (sft / "adapter_model.safetensors").write_bytes(b"w"); (sft / "adapter_config.json").write_text("{}")
    hf = tmp_path / "Qwen3-1.7B"; hf.mkdir()
    (hf / "config.json").write_text("c")
    out = tmp_path / "out"
    r = run("pack", str(out), env={"VERSION": "v2", "DATA_DIR": str(data), "SFT_DIR": str(sft), "HF_BASE": str(hf), "ALLOW_DIRTY": "1"})
    assert r.returncode == 0, r.stdout + r.stderr
    tarfile.open(out / "vln_sft_v2_upload.tar").extractall(out, filter="data")
    assert "data/system.txt" in tarfile.open(out / "vln_sft_v2_data.tar").getnames()
    assert "VERSION=v2" in r.stdout
