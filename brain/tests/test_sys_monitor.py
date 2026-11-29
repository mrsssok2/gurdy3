"""scripts/sys_monitor.py parsers (the collectors themselves need WSL / nvidia-smi / powershell and are smoke-tested live)."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("sys_monitor", Path(__file__).resolve().parents[2] / "scripts/sys_monitor.py")
sm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sm)


def test_meminfo():
    d = sm.parse_meminfo("MemTotal: 8133632 kB\nMemAvailable: 6285312 kB\nSwapTotal: 8388608 kB\nSwapFree: 8126464 kB\nDirty: 2048 kB\n")
    assert d == {"mem_total_mb": 7943, "mem_avail_mb": 6138, "mem_used_mb": 1805, "swap_total_mb": 8192, "swap_used_mb": 256, "dirty_mb": 2}


def test_nvsmi():
    d = sm.parse_nvsmi("41.20, [N/A], 63, 2370, 6141, 98, 2370, 0x0000000000000000")
    assert d["gpu_power_draw"] == 41.2 and d["gpu_power_limit"] is None and d["gpu_temperature_gpu"] == 63
    assert d["gpu_memory_used"] == 2370 and d["gpu_clocks_throttle_reasons_active"] == "0x0000000000000000"
