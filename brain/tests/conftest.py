import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "gurdy_core",):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

# INC-20261129-11: never the real shared GPU lock (~/projects/.gpu_lock) from a test. Scripts under test take it via scripts/gpu_lock.sh
# (GPU_LOCK, default the real one): test_final_eval_wall_timeout ran p5_final_eval.sh with the real lock, waited behind the overnight
# batch until its 120 s timeout (and would TAKE the shared lock when it is free). Every test process gets a private lock file by default;
# tests that set their own GPU_LOCK keep it.
import os as _os
import tempfile as _tempfile

if "GPU_LOCK" not in _os.environ or _os.path.realpath(_os.environ["GPU_LOCK"]) == _os.path.realpath(
        _os.path.expanduser("~/projects/.gpu_lock")):
    _os.environ["GPU_LOCK"] = _os.path.join(_tempfile.mkdtemp(prefix="gurdy3_test_lock_"), "gpu_lock")
for _k in ("GPU_LOCK_OWNER_PID", "GPU_LOCK_HOLDER_PID"):
    _os.environ.pop(_k, None)                     # a test started from inside a locked batch must not count as its nested child
