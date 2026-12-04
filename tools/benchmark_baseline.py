#!/usr/bin/env python3
"""Milestone F2 on-device observability & baseline benchmark snapshot for Umbrella Kernel.

Zero external dependencies (Python 3 stdlib only). Designed to run in Android Termux
(with or without root) to record repeatable before/after metrics across F1 -> F3 builds.
"""
import argparse
import gzip
import hashlib
import json
import os
import platform
import subprocess
import tempfile
import time
from pathlib import Path


def read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return None


def collect_cpufreq() -> list[dict]:
    cpus = []
    base = Path("/sys/devices/system/cpu")
    if not base.is_dir():
        return cpus
    for cpu_dir in sorted(base.glob("cpu[0-9]*"), key=lambda p: int(p.name[3:])):
        cf = cpu_dir / "cpufreq"
        if not cf.is_dir():
            continue
        cpus.append({
            "cpu": cpu_dir.name,
            "governor": read_text(cf / "scaling_governor"),
            "min_khz": read_text(cf / "scaling_min_freq"),
            "max_khz": read_text(cf / "scaling_max_freq"),
            "cur_khz": read_text(cf / "scaling_cur_freq"),
        })
    return cpus


def collect_psi() -> dict[str, str | None]:
    return {
        name: read_text(Path(f"/proc/pressure/{name}"))
        for name in ("cpu", "io", "memory")
    }


def collect_thermals() -> list[dict]:
    zones = []
    base = Path("/sys/class/thermal")
    if not base.is_dir():
        return zones
    for tz in sorted(base.glob("thermal_zone*")):
        ztype = read_text(tz / "type")
        temp = read_text(tz / "temp")
        if ztype and temp is not None:
            try:
                temp_c = round(int(temp) / 1000.0, 2)
            except ValueError:
                temp_c = None
            zones.append({"zone": tz.name, "type": ztype, "temp_c": temp_c})
    return zones[:25]


def collect_block_queues() -> dict[str, dict]:
    queues = {}
    for dev in ("sda", "sdb", "sdc", "zram0", "dm-0"):
        q = Path(f"/sys/block/{dev}/queue")
        if not q.is_dir():
            continue
        queues[dev] = {
            "scheduler": read_text(q / "scheduler"),
            "read_ahead_kb": read_text(q / "read_ahead_kb"),
            "nr_requests": read_text(q / "nr_requests"),
        }
    return queues


def collect_meminfo() -> dict[str, str]:
    wanted = ("MemTotal", "MemFree", "MemAvailable", "Buffers", "Cached", "SwapTotal", "SwapFree")
    out = {}
    raw = read_text(Path("/proc/meminfo")) or ""
    for line in raw.splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        if k in wanted:
            out[k] = v.strip()
    return out


def collect_config_markers() -> dict[str, str | None]:
    markers = ("CONFIG_MODULE_SIG_PROTECT", "CONFIG_PREEMPT", "CONFIG_HZ", "CONFIG_SCHED_WALT")
    result: dict[str, str | None] = {m: None for m in markers}
    cfg_path = Path("/proc/config.gz")
    if not cfg_path.is_file():
        return result
    try:
        text = gzip.decompress(cfg_path.read_bytes()).decode("utf-8", errors="replace")
    except OSError:
        return result
    for line in text.splitlines():
        for m in markers:
            if line.startswith(m + "=") or line == f"# {m} is not set":
                result[m] = line
    return result


def run_microbench() -> dict:
    # Deterministic SHA-256 CPU throughput micro-benchmark (16 MiB)
    payload = b"UmbrellaKernelF2" * (1024 * 1024)
    t0 = time.perf_counter()
    digest = hashlib.sha256(payload).hexdigest()
    cpu_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    # Sequential write + fsync + read micro-benchmark (16 MiB in temp dir)
    with tempfile.TemporaryDirectory() as tmp:
        fpath = Path(tmp) / "bench.bin"
        t1 = time.perf_counter()
        with open(fpath, "wb") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        write_ms = round((time.perf_counter() - t1) * 1000.0, 2)

        t2 = time.perf_counter()
        _ = fpath.read_bytes()
        read_ms = round((time.perf_counter() - t2) * 1000.0, 2)

    return {
        "sha256_16mib_ms": cpu_ms,
        "sha256_verify": digest[:12],
        "seq_write_fsync_16mib_ms": write_ms,
        "seq_read_16mib_ms": read_ms,
    }


def collect_snapshot(label: str) -> dict:
    try:
        lsmod_out = subprocess.check_output(["lsmod"], text=True, stderr=subprocess.DEVNULL)
        loaded_modules = max(0, len(lsmod_out.strip().splitlines()) - 1)
    except (OSError, subprocess.CalledProcessError):
        loaded_modules = None

    return {
        "schema_version": 1,
        "label": label,
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "uname": {
            "release": platform.release(),
            "version": platform.version(),
            "machine": platform.machine(),
        },
        "proc_version": read_text(Path("/proc/version")),
        "loaded_modules": loaded_modules,
        "config_markers": collect_config_markers(),
        "cpufreq": collect_cpufreq(),
        "meminfo": collect_meminfo(),
        "zram0_mm_stat": read_text(Path("/sys/block/zram0/mm_stat")),
        "psi": collect_psi(),
        "block_queues": collect_block_queues(),
        "thermals": collect_thermals(),
        "microbench": run_microbench(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", default="f1-baseline", help="Label for this benchmark snapshot")
    parser.add_argument("--output", required=True, help="Output JSON path")
    args = parser.parse_args()

    snap = collect_snapshot(args.label)
    out = Path(args.output)
    out.write_text(json.dumps(snap, indent=2) + "\n", encoding="utf-8")
    mb = snap["microbench"]
    print(
        f"Snapshot '{args.label}' saved -> {out}\n"
        f"  kernel:  {snap['uname']['release']}\n"
        f"  modules: {snap['loaded_modules']}\n"
        f"  cpu16m:  {mb['sha256_16mib_ms']} ms | write16m: {mb['seq_write_fsync_16mib_ms']} ms | read16m: {mb['seq_read_16mib_ms']} ms"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
