#!/usr/bin/env python3
"""Compare two Umbrella Kernel benchmark_baseline.py JSON snapshots with thermal-parity checks.

Pure Python stdlib. Prevents false conclusions when one run was thermally throttled.
"""
import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


def _parse_psi_avg60(psi_blob: str | None) -> float | None:
    if not psi_blob:
        return None
    m = re.search(r"some\s+avg10=[0-9.]+\s+avg60=([0-9.]+)", psi_blob)
    return float(m.group(1)) if m else None


def _parse_zram_ratio(mm_stat: str | None) -> float | None:
    if not mm_stat:
        return None
    parts = mm_stat.split()
    if len(parts) < 2:
        return None
    try:
        orig, compr = int(parts[0]), int(parts[1])
        return round(orig / compr, 2) if compr > 0 else None
    except ValueError:
        return None


def _thermal_info(snap: dict[str, Any]) -> dict[str, Any]:
    tg = snap.get("thermal_guard")
    if isinstance(tg, dict):
        return tg
    # Backwards-compatible fallback for schema_version 1 snapshots
    cpufreq = snap.get("cpufreq") or []
    thermals = snap.get("thermals") or []
    big_caps = [
        int(c["max_khz"])
        for c in cpufreq
        if c.get("cpu") in ("cpu4", "cpu5", "cpu6", "cpu7") and str(c.get("max_khz", "")).isdigit()
    ]
    cpu_temps = [
        z["temp_c"]
        for z in thermals
        if isinstance(z.get("temp_c"), (int, float))
        and any(tok in str(z.get("type", "")).lower() for tok in ("cpu", "cpuss"))
    ]
    min_cap = min(big_caps) if big_caps else None
    return {
        "cpu_max_temp_c": max(cpu_temps) if cpu_temps else None,
        "big_cluster_max_khz": min_cap,
        "likely_throttled": (min_cap is not None and min_cap < 2000000),
    }


def compare_snapshots(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    tg_before = _thermal_info(before)
    tg_after = _thermal_info(after)

    warnings: list[str] = []
    if tg_before.get("likely_throttled"):
        warnings.append(
            f"BEFORE snapshot was likely thermally throttled (big_cluster_max_khz={tg_before.get('big_cluster_max_khz')})"
        )
    if tg_after.get("likely_throttled"):
        warnings.append(
            f"AFTER snapshot was likely thermally throttled (big_cluster_max_khz={tg_after.get('big_cluster_max_khz')})"
        )
    cb, ca = tg_before.get("big_cluster_max_khz"), tg_after.get("big_cluster_max_khz")
    if isinstance(cb, int) and isinstance(ca, int) and cb != ca:
        warnings.append(f"Big-cluster max_khz mismatch ({cb} vs {ca} kHz); re-test at matching frequency cap")
    tb, ta = tg_before.get("cpu_max_temp_c"), tg_after.get("cpu_max_temp_c")
    if isinstance(tb, (int, float)) and isinstance(ta, (int, float)) and abs(ta - tb) > 5.0:
        warnings.append(f"CPU temperature delta is {ta - tb:+.1f} C (> 5.0 C); re-test at matching temperature")

    mb_b = before.get("microbench") or {}
    mb_a = after.get("microbench") or {}
    microbench_deltas: dict[str, dict[str, Any]] = {}
    # Snapshots predating cold_read_fadvise measured warm (page-cache) reads; comparing them
    # against cold reads yields false regressions. Missing field is treated as warm (False).
    read_mode_b = bool(mb_b.get("cold_read_fadvise", False))
    read_mode_a = bool(mb_a.get("cold_read_fadvise", False))
    read_incomparable = read_mode_b != read_mode_a
    if read_incomparable:
        warnings.append(
            f"Read methodology mismatch (cold_read_fadvise {read_mode_b} vs {read_mode_a}); "
            "seq_read and rand4k comparisons are INCOMPARABLE, re-baseline with the same method"
        )
    for metric in (
        "sha256_16mib_ms",
        "seq_write_fsync_16mib_ms",
        "seq_read_16mib_ms",
        "rand4k_read_p50_ms",
        "rand4k_read_p95_ms",
        "rand4k_read_p99_ms",
    ):
        vb, va = mb_b.get(metric), mb_a.get(metric)
        if isinstance(vb, (int, float)) and isinstance(va, (int, float)) and vb > 0:
            pct = round(((va - vb) / vb) * 100.0, 2)
            # Lower latency/time is better
            verdict = "BETTER" if pct <= -3.0 else ("WORSE" if pct >= 3.0 else "NEUTRAL")
            if read_incomparable and (metric.startswith("seq_read") or metric.startswith("rand4k")):
                verdict = "INCOMPARABLE"
            microbench_deltas[metric] = {
                "before": vb,
                "after": va,
                "delta_pct": pct,
                "verdict": verdict,
            }

    psi_deltas: dict[str, dict[str, float | None]] = {}
    for domain in ("cpu", "io", "memory"):
        pb = _parse_psi_avg60((before.get("psi") or {}).get(domain))
        pa = _parse_psi_avg60((after.get("psi") or {}).get(domain))
        psi_deltas[domain] = {"before_avg60": pb, "after_avg60": pa}

    rt_b = before.get("runtime_tunables") or {}
    rt_a = after.get("runtime_tunables") or {}
    tunable_diffs = {
        k: {"before": rt_b.get(k), "after": rt_a.get(k)}
        for k in sorted(set(rt_b) | set(rt_a))
        if k != "umbrella_capabilities" and rt_b.get(k) != rt_a.get(k)
    }

    return {
        "before_label": before.get("label"),
        "after_label": after.get("label"),
        "thermal_parity_ok": len(warnings) == 0,
        "warnings": warnings,
        "thermal_guard": {"before": tg_before, "after": tg_after},
        "loaded_modules": {
            "before": before.get("loaded_modules"),
            "after": after.get("loaded_modules"),
        },
        "zram_compression_ratio": {
            "before": _parse_zram_ratio(before.get("zram0_mm_stat")),
            "after": _parse_zram_ratio(after.get("zram0_mm_stat")),
        },
        "psi": psi_deltas,
        "microbench": microbench_deltas,
        "runtime_tunables_diff": tunable_diffs,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, required=True, help="Baseline snapshot JSON")
    parser.add_argument("--after", type=Path, required=True, help="Candidate snapshot JSON")
    parser.add_argument("--json-out", type=Path, help="Optional JSON report path")
    args = parser.parse_args()

    before = json.loads(args.before.read_text(encoding="utf-8"))
    after = json.loads(args.after.read_text(encoding="utf-8"))
    report = compare_snapshots(before, after)

    if args.json_out:
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"=== Umbrella Baseline Comparison: {report['before_label']} -> {report['after_label']} ===")
    print(f"Thermal parity OK : {report['thermal_parity_ok']}")
    for w in report["warnings"]:
        print(f"  WARN: {w}")
    print(f"Loaded modules    : {report['loaded_modules']['before']} -> {report['loaded_modules']['after']}")
    print(
        f"ZRAM ratio        : {report['zram_compression_ratio']['before']}x -> "
        f"{report['zram_compression_ratio']['after']}x"
    )
    print("Microbench (lower is better):")
    for metric, info in report["microbench"].items():
        print(
            f"  {metric:26s}: {info['before']:8.3f} -> {info['after']:8.3f} ms "
            f"({info['delta_pct']:+6.2f}% | {info['verdict']})"
        )
    if report["runtime_tunables_diff"]:
        print("Runtime tunables changed:")
        for k, diff in report["runtime_tunables_diff"].items():
            print(f"  {k}: {diff['before']!r} -> {diff['after']!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
