#!/usr/bin/env python3
"""Collect repeatable on-device hardware baseline & F2/F3 observability snapshot for kunzite.

Pure Python stdlib (no root required for read-only sysfs/proc metrics; uses Termux or Linux Python 3).
"""
import argparse
import gzip
import hashlib
import json
import os
import platform
import statistics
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
    for idx in range(16):
        cdir = base / f"cpu{idx}" / "cpufreq"
        if not cdir.is_dir():
            continue
        cpus.append({
            "cpu": f"cpu{idx}",
            "governor": read_text(cdir / "scaling_governor"),
            "min_khz": read_text(cdir / "scaling_min_freq"),
            "max_khz": read_text(cdir / "scaling_max_freq"),
            "cur_khz": read_text(cdir / "scaling_cur_freq"),
        })
    return cpus


def collect_psi() -> dict[str, str | None]:
    return {
        name: read_text(Path(f"/proc/pressure/{name}"))
        for name in ("cpu", "io", "memory")
    }


def _thermal_zone_sort_key(path: Path) -> tuple[int, str]:
    suffix = path.name.removeprefix("thermal_zone")
    return (int(suffix), path.name) if suffix.isdigit() else (10**9, path.name)


def collect_thermals() -> list[dict]:
    zones = []
    base = Path("/sys/class/thermal")
    if not base.is_dir():
        return zones
    for tz in sorted(base.glob("thermal_zone*"), key=_thermal_zone_sort_key):
        ztype = read_text(tz / "type")
        temp = read_text(tz / "temp")
        if ztype and temp is not None:
            try:
                temp_c = round(int(temp) / 1000.0, 2)
            except ValueError:
                temp_c = None
            zones.append({"zone": tz.name, "type": ztype, "temp_c": temp_c})
    return zones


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
            "wbt_lat_usec": read_text(q / "wbt_lat_usec"),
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
    markers = (
        "CONFIG_MODULE_SIG_PROTECT",
        "CONFIG_PREEMPT",
        "CONFIG_HZ",
        "CONFIG_SCHED_WALT",
        "CONFIG_DEFAULT_TCP_CONG",
        "CONFIG_DEFAULT_NET_SCH",
        "CONFIG_BLK_WBT_MQ",
        "CONFIG_WQ_POWER_EFFICIENT_DEFAULT",
        "CONFIG_RCU_NOCB_CPU_DEFAULT_ALL",
        "CONFIG_RCU_LAZY_DEFAULT_OFF",
    )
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


def collect_runtime_tunables() -> dict[str, str | None]:
    return {
        "umbrella_version": read_text(Path("/sys/kernel/umbrella/version")),
        "umbrella_capabilities": read_text(Path("/sys/kernel/umbrella/capabilities")),
        "tcp_congestion_control": read_text(Path("/proc/sys/net/ipv4/tcp_congestion_control")),
        "default_qdisc": read_text(Path("/proc/sys/net/core/default_qdisc")),
        "wq_power_efficient": read_text(Path("/sys/module/workqueue/parameters/power_efficient")),
        "rcu_lazy_enabled": read_text(Path("/sys/module/rcutree/parameters/enable_rcu_lazy")),
        "sda_wbt_lat_usec": read_text(Path("/sys/block/sda/queue/wbt_lat_usec")),
    }


def compute_thermal_guard(cpufreq: list[dict], thermals: list[dict]) -> dict:
    cpu_temps = [
        z["temp_c"]
        for z in thermals
        if isinstance(z.get("temp_c"), (int, float))
        and any(tok in str(z.get("type", "")).lower() for tok in ("cpu", "cpuss"))
    ]
    big_max_khz = []
    for entry in cpufreq:
        if entry.get("cpu") in ("cpu4", "cpu5", "cpu6", "cpu7") and entry.get("max_khz"):
            try:
                big_max_khz.append(int(entry["max_khz"]))
            except ValueError:
                pass
    min_big_cap = min(big_max_khz) if big_max_khz else None
    max_cpu_temp = max(cpu_temps) if cpu_temps else None
    return {
        "cpu_max_temp_c": max_cpu_temp,
        "big_cluster_max_khz": min_big_cap,
        "likely_throttled": (min_big_cap is not None and min_big_cap < 1850000),
    }


def _kernel_uname() -> dict[str, str]:
    if hasattr(os, "uname"):
        u = os.uname()
        return {"release": u.release, "version": u.version, "machine": u.machine}
    return {
        "release": platform.release(),
        "version": platform.version(),
        "machine": platform.machine(),
    }


def run_microbench(iterations: int = 3) -> dict:
    # Deterministic SHA-256 CPU throughput + cold-read UFS storage micro-benchmark (16 MiB)
    payload = b"UmbrellaKernelF2" * (1024 * 1024)
    cpu_samples: list[float] = []
    write_samples: list[float] = []
    read_samples: list[float] = []
    digest = ""
    fadvise_used = hasattr(os, "posix_fadvise") and hasattr(os, "POSIX_FADV_DONTNEED")

    with tempfile.TemporaryDirectory() as tmp:
        fpath = Path(tmp) / "bench.bin"
        for _ in range(max(1, iterations)):
            t0 = time.perf_counter()
            digest = hashlib.sha256(payload).hexdigest()
            cpu_samples.append(round((time.perf_counter() - t0) * 1000.0, 2))

            t1 = time.perf_counter()
            with open(fpath, "wb") as f:
                f.write(payload)
                f.flush()
                os.fsync(f.fileno())
                if fadvise_used:
                    try:
                        os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
                    except OSError:
                        fadvise_used = False
            write_samples.append(round((time.perf_counter() - t1) * 1000.0, 2))

            t2 = time.perf_counter()
            with open(fpath, "rb") as f:
                if fadvise_used:
                    try:
                        os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
                    except OSError:
                        pass
                _ = f.read()
            read_samples.append(round((time.perf_counter() - t2) * 1000.0, 2))

    return {
        "iterations": max(1, iterations),
        "cold_read_fadvise": fadvise_used,
        "sha256_16mib_ms": round(statistics.median(cpu_samples), 2),
        "sha256_samples_ms": cpu_samples,
        "sha256_verify": digest[:12],
        "seq_write_fsync_16mib_ms": round(statistics.median(write_samples), 2),
        "seq_write_samples_ms": write_samples,
        "seq_read_16mib_ms": round(statistics.median(read_samples), 2),
        "seq_read_samples_ms": read_samples,
    }


def collect_snapshot(label: str, iterations: int = 3) -> dict:
    try:
        lsmod_out = subprocess.check_output(["lsmod"], text=True, stderr=subprocess.DEVNULL)
        loaded_modules = max(0, len(lsmod_out.strip().splitlines()) - 1)
    except (OSError, subprocess.CalledProcessError):
        loaded_modules = None

    cpufreq = collect_cpufreq()
    thermals = collect_thermals()
    return {
        "schema_version": 2,
        "label": label,
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "uname": _kernel_uname(),
        "proc_version": read_text(Path("/proc/version")),
        "loaded_modules": loaded_modules,
        "config_markers": collect_config_markers(),
        "runtime_tunables": collect_runtime_tunables(),
        "thermal_guard": compute_thermal_guard(cpufreq, thermals),
        "cpufreq": cpufreq,
        "meminfo": collect_meminfo(),
        "zram0_mm_stat": read_text(Path("/sys/block/zram0/mm_stat")),
        "psi": collect_psi(),
        "block_queues": collect_block_queues(),
        "thermals": thermals,
        "microbench": run_microbench(iterations=iterations),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", default="f3-baseline", help="Label for this benchmark snapshot")
    parser.add_argument("--iterations", type=int, default=3, help="Microbench iterations (median reported)")
    parser.add_argument("--output", required=True, help="Output JSON path")
    args = parser.parse_args()

    snap = collect_snapshot(args.label, iterations=args.iterations)
    out = Path(args.output)
    out.write_text(json.dumps(snap, indent=2) + "\n", encoding="utf-8")
    mb = snap["microbench"]
    tg = snap["thermal_guard"]
    print(
        f"Snapshot '{args.label}' saved -> {out}\n"
        f"  kernel:   {snap['uname']['release']}\n"
        f"  modules:  {snap['loaded_modules']}\n"
        f"  thermal:  max_cpu={tg['cpu_max_temp_c']} C | big_cap={tg['big_cluster_max_khz']} kHz | throttled={tg['likely_throttled']}\n"
        f"  cpu16m:   {mb['sha256_16mib_ms']} ms (median of {mb['iterations']}) | "
        f"write16m: {mb['seq_write_fsync_16mib_ms']} ms | read16m: {mb['seq_read_16mib_ms']} ms (fadvise={mb['cold_read_fadvise']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
