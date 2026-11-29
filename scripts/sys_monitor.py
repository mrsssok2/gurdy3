#!/usr/bin/env python3
"""System monitor for long GPU / Gazebo batches (written 2026-11-29 after INC-20261129-01: the machine froze twice during
YOLO training and nothing had recorded memory / GPU / power, so the cause could not be established).

Every INTERVAL s one JSON line, flushed AND fsync'd (survives a freeze / forced power-off up to the last line):
  WSL      /proc/meminfo: mem total / available / used, swap used, dirty; load average
  GPU      nvidia-smi: power draw / limit, temperature, memory used / total, utilisation, clocks throttle reasons
  Windows  one long-lived powershell.exe child (never one process per sample): vmmem / vmmemWSL working set + private bytes,
           free physical memory, commit used / limit, AC online, charging / discharging, battery % and mWh, charge /
           discharge rate (newest sample of the child, age in s)
  Docker   (every DOCKER_EVERY samples) per-container memory from `docker stats --no-stream`
A collector that fails gives null fields + an "err" entry, never stops the monitor.

  python3 scripts/sys_monitor.py OUT.jsonl [--interval 10] [--docker-every 3]       (SIGTERM / SIGINT: clean stop)
"""
import argparse
import json
import os
import shutil
import signal
import subprocess
import threading
import time

NVSMI_FIELDS = ["power.draw", "power.limit", "temperature.gpu", "memory.used", "memory.total", "utilization.gpu",
                "clocks.sm", "clocks_throttle_reasons.active"]

PS_LOOP = r"""
$ErrorActionPreference = 'SilentlyContinue'
while ($true) {
  $d = [ordered]@{}
  $vm = Get-Process -Name vmmem, vmmemWSL
  $d.vmmem_ws_mb = [math]::Round((($vm | Measure-Object WorkingSet64 -Sum).Sum) / 1MB)
  $d.vmmem_private_mb = [math]::Round((($vm | Measure-Object PrivateMemorySize64 -Sum).Sum) / 1MB)
  $os = Get-CimInstance Win32_OperatingSystem
  $d.win_free_mb = [math]::Round($os.FreePhysicalMemory / 1KB)
  $d.win_total_mb = [math]::Round($os.TotalVisibleMemorySize / 1KB)
  $d.win_commit_used_mb = [math]::Round(($os.TotalVirtualMemorySize - $os.FreeVirtualMemory) / 1KB)
  $d.win_commit_limit_mb = [math]::Round($os.TotalVirtualMemorySize / 1KB)
  $b = Get-CimInstance -Namespace root/wmi -ClassName BatteryStatus | Select-Object -First 1
  $d.ac_online = $b.PowerOnline; $d.charging = $b.Charging; $d.discharging = $b.Discharging
  $d.battery_mwh = $b.RemainingCapacity; $d.charge_rate_mw = $b.ChargeRate; $d.discharge_rate_mw = $b.DischargeRate
  $d.battery_pct = (Get-CimInstance Win32_Battery | Select-Object -First 1).EstimatedChargeRemaining
  [Console]::Out.WriteLine(($d | ConvertTo-Json -Compress)); [Console]::Out.Flush()
  Start-Sleep -Seconds __INTERVAL__
}
"""


def parse_meminfo(text):
    """/proc/meminfo text -> MiB values the monitor reports."""
    kb = {}
    for line in text.splitlines():
        k, _, v = line.partition(":")
        if v.strip():
            kb[k.strip()] = int(v.split()[0])
    mb = lambda k: round(kb[k] / 1024) if k in kb else None  # noqa: E731
    out = {"mem_total_mb": mb("MemTotal"), "mem_avail_mb": mb("MemAvailable"), "swap_total_mb": mb("SwapTotal"),
           "dirty_mb": mb("Dirty")}
    if out["mem_total_mb"] is not None and out["mem_avail_mb"] is not None:
        out["mem_used_mb"] = out["mem_total_mb"] - out["mem_avail_mb"]
    if "SwapTotal" in kb and "SwapFree" in kb:
        out["swap_used_mb"] = round((kb["SwapTotal"] - kb["SwapFree"]) / 1024)
    return out


def parse_nvsmi(line):
    """One `nvidia-smi --query-gpu=... --format=csv,noheader,nounits` line -> dict (numbers where possible)."""
    out = {}
    for k, v in zip(NVSMI_FIELDS, [x.strip() for x in line.split(",")]):
        key = "gpu_" + k.replace(".", "_")
        try:
            out[key] = float(v)
        except ValueError:
            out[key] = None if v in ("[N/A]", "N/A", "") else v
    return out


def nvidia_smi_path():
    for p in ("/usr/lib/wsl/lib/nvidia-smi", shutil.which("nvidia-smi") or ""):
        if p and os.path.exists(p):
            return p
    return None


class WindowsSampler:
    """Long-lived powershell.exe loop; keeps the newest line."""

    def __init__(self, interval):
        self.latest, self.t = None, None
        exe = shutil.which("powershell.exe") or "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
        if not os.path.exists(exe) and not shutil.which("powershell.exe"):
            self.proc = None
            return
        self.proc = subprocess.Popen([exe, "-NoProfile", "-NonInteractive", "-Command", PS_LOOP.replace("__INTERVAL__", str(int(interval)))],
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, text=True,
                                     cwd="/mnt/c" if os.path.isdir("/mnt/c") else None)
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.proc.stdout:
            line = line.strip()
            if line.startswith("{"):
                try:
                    self.latest, self.t = json.loads(line), time.time()
                except ValueError:
                    pass

    def sample(self):
        if self.latest is None:
            return {"win_err": "no sample yet" if self.proc else "no powershell.exe"}
        return dict(self.latest, win_age_s=round(time.time() - self.t, 1))

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()


def docker_mem():
    r = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.Name}} {{.MemUsage}}"], capture_output=True, text=True, timeout=8)
    return {ln.split(" ", 1)[0]: ln.split(" ", 1)[1].split(" / ")[0] for ln in r.stdout.splitlines() if " " in ln}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--interval", type=float, default=10.0)
    ap.add_argument("--docker-every", type=int, default=3)
    a = ap.parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    stop = threading.Event()
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: stop.set())
    win, nvsmi, n = WindowsSampler(a.interval), nvidia_smi_path(), 0
    fd = os.open(a.out, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        while not stop.is_set():
            d, err = {"t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, {}
            try:
                d.update(parse_meminfo(open("/proc/meminfo").read()))
                d["load1"] = os.getloadavg()[0]
            except Exception as e:  # noqa: BLE001
                err["mem"] = str(e)[:120]
            if nvsmi:
                try:
                    r = subprocess.run([nvsmi, "--query-gpu=" + ",".join(NVSMI_FIELDS), "--format=csv,noheader,nounits"],
                                       capture_output=True, text=True, timeout=8)
                    d.update(parse_nvsmi(r.stdout.strip().splitlines()[0]))
                except Exception as e:  # noqa: BLE001
                    err["gpu"] = str(e)[:120]
            else:
                err["gpu"] = "no nvidia-smi"
            d.update(win.sample())
            if a.docker_every and n % a.docker_every == 0:
                try:
                    d["docker_mem"] = docker_mem()
                except Exception as e:  # noqa: BLE001
                    err["docker"] = str(e)[:120]
            if err:
                d["err"] = err
            os.write(fd, (json.dumps(d) + "\n").encode())
            os.fsync(fd)
            n += 1
            stop.wait(a.interval)
    finally:
        win.stop()
        os.close(fd)


if __name__ == "__main__":
    main()
