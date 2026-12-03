"""INC-20261203-07: vla_wheelhouse.sh holds the GPU lock around every docker step; body in main(); no kills."""
from pathlib import Path

S = (Path(__file__).resolve().parents[2] / "scripts/vla_wheelhouse.sh").read_text()


def test_docker_steps_hold_the_lock():
    body = S[S.index("\nmain() {"):]
    res, bld = body[body.index("resolve() {"):body.index("download() {")], body[body.index("build() {"):body.index("status() {")]
    assert res.index('gpu_lock_acquire "gurdy3:vla_wheelhouse_resolve"') < res.index("docker run")
    assert bld.index('gpu_lock_acquire "gurdy3:vla_wheelhouse_build"') < bld.index("docker build")
    assert "gpu_lock_release" in res and "gpu_lock_release" in bld and "--network=none" in (Path(__file__).resolve().parents[2] / "docker/vla/Dockerfile.offline").read_text()
    assert "pkill" not in S and "killall" not in S


def test_offline_dockerfile_installs_exact_set_without_evdev():
    d = (Path(__file__).resolve().parents[2] / "docker/vla/Dockerfile.offline").read_text()
    assert "--no-index --no-deps --no-build-isolation" in d and "evdev" not in d.split("RUN", 1)[1].split("ENV")[0].replace("evdev (", "")
    assert "SmolVLAPolicy" in d and "--network=none" in d
