#!/usr/bin/env python3
"""Unit tests for benchmark_baseline.py and extract_boot_signing_cert.py."""
import hashlib
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import benchmark_baseline  # noqa: E402
import compare_baselines  # noqa: E402
import extract_boot_signing_cert  # noqa: E402
from gki_module_trust import certificate_der  # noqa: E402


class BenchmarkAndCertTests(unittest.TestCase):
    def test_thermal_zone_numeric_sort_key(self) -> None:
        names = [Path(f"/sys/class/thermal/thermal_zone{i}") for i in (10, 2, 0, 31, 4, 1)]
        ordered = [p.name for p in sorted(names, key=benchmark_baseline._thermal_zone_sort_key)]
        self.assertEqual(
            ordered,
            ["thermal_zone0", "thermal_zone1", "thermal_zone2", "thermal_zone4", "thermal_zone10", "thermal_zone31"],
        )

    def test_thermal_guard_detects_big_cluster_throttling(self) -> None:
        cpufreq_throttled = [{"cpu": "cpu4", "max_khz": "1651200"}, {"cpu": "cpu7", "max_khz": "1651200"}]
        thermals = [{"zone": "thermal_zone24", "type": "cpu-0-0", "temp_c": 47.0}]
        guard = benchmark_baseline.compute_thermal_guard(cpufreq_throttled, thermals)
        self.assertTrue(guard["likely_throttled"])
        self.assertEqual(guard["big_cluster_max_khz"], 1651200)
        self.assertEqual(guard["cpu_max_temp_c"], 47.0)

        cpufreq_full = [{"cpu": "cpu4", "max_khz": "1900800"}]
        guard_ok = benchmark_baseline.compute_thermal_guard(cpufreq_full, thermals)
        self.assertFalse(guard_ok["likely_throttled"])

    def test_kernel_uname_uses_os_uname(self) -> None:
        u = benchmark_baseline._kernel_uname()
        self.assertEqual(u["release"], os.uname().release)

    def test_microbench_median_and_rand4k_percentiles(self) -> None:
        res = benchmark_baseline.run_microbench(iterations=2, rand4k_ops=32)
        self.assertEqual(res["iterations"], 2)
        self.assertEqual(len(res["sha256_samples_ms"]), 2)
        self.assertEqual(len(res["seq_write_samples_ms"]), 2)
        self.assertEqual(len(res["seq_read_samples_ms"]), 2)
        self.assertEqual(res["sha256_verify"], "599b5bfc6502")
        self.assertEqual(res["rand4k_read_ops"], 32)
        self.assertLessEqual(res["rand4k_read_p50_ms"], res["rand4k_read_p95_ms"])
        self.assertLessEqual(res["rand4k_read_p95_ms"], res["rand4k_read_p99_ms"])

    def test_vmstat_and_sched_efficiency_parsers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vm = Path(tmp) / "vmstat"
            vm.write_text("pswpin 100\npswpout 250\npgscan_kswapd 5000\nignored_key 99\n", encoding="utf-8")
            parsed_vm = benchmark_baseline.collect_vmstat(vm)
            self.assertEqual(parsed_vm, {"pswpin": 100, "pswpout": 250, "pgscan_kswapd": 5000})

            st = Path(tmp) / "stat"
            st.write_text("cpu  1 2 3 4\nintr 98765 1 2\nctxt 543210\nprocesses 1234\n", encoding="utf-8")
            si = Path(tmp) / "softirqs"
            si.write_text(
                "                    CPU0       CPU1\n"
                "         TIMER:      100        200\n"
                "           RCU:       50         75\n"
                "         SCHED:       10         20\n",
                encoding="utf-8",
            )
            eff = benchmark_baseline.collect_sched_efficiency(st, si)
            self.assertEqual(eff["stat"], {"intr": 98765, "ctxt": 543210, "processes": 1234})
            self.assertEqual(eff["softirqs"], {"TIMER": 300, "RCU": 125, "SCHED": 30})

    def test_compare_baselines_flags_throttling_and_computes_deltas(self) -> None:
        before = {
            "label": "f1",
            "loaded_modules": 451,
            "thermal_guard": {"cpu_max_temp_c": 42.0, "big_cluster_max_khz": 1900800, "likely_throttled": False},
            "zram0_mm_stat": "2000 500 0 0",
            "psi": {"cpu": "some avg10=1.00 avg60=2.00 avg300=3.00 total=100"},
            "microbench": {"sha256_16mib_ms": 20.0, "rand4k_read_p99_ms": 1.00},
            "runtime_tunables": {"default_qdisc": "pfifo_fast", "rcu_lazy_enabled": "N"},
        }
        after = {
            "label": "f3-iter4",
            "loaded_modules": 451,
            "thermal_guard": {"cpu_max_temp_c": 48.0, "big_cluster_max_khz": 1651200, "likely_throttled": True},
            "zram0_mm_stat": "3000 500 0 0",
            "psi": {"cpu": "some avg10=0.50 avg60=1.00 avg300=2.00 total=50"},
            "microbench": {"sha256_16mib_ms": 18.0, "rand4k_read_p99_ms": 1.20},
            "runtime_tunables": {"default_qdisc": "fq", "rcu_lazy_enabled": "Y"},
        }
        rep = compare_baselines.compare_snapshots(before, after)
        self.assertFalse(rep["thermal_parity_ok"])
        self.assertEqual(len(rep["warnings"]), 2)
        self.assertEqual(rep["microbench"]["sha256_16mib_ms"]["verdict"], "BETTER")
        self.assertEqual(rep["microbench"]["rand4k_read_p99_ms"]["verdict"], "WORSE")
        self.assertEqual(rep["zram_compression_ratio"], {"before": 4.0, "after": 6.0})
        self.assertIn("default_qdisc", rep["runtime_tunables_diff"])

    def test_extract_boot_signing_cert_round_trip(self) -> None:
        der = certificate_der(ROOT / "config/keys/kunzite-stock-module-signing.pem")
        khead = bytearray(128)
        khead[0:2] = b"MZ"
        khead[0x38:0x3C] = b"ARMd"
        fake_kernel = bytes(khead) + der + (b"\x00" * 128)
        certs = extract_boot_signing_cert.extract_embedded_certs(fake_kernel)
        self.assertEqual(len(certs), 1)
        self.assertEqual(certs[0]["certificate_sha256"], hashlib.sha256(der).hexdigest())
        self.assertTrue(certs[0]["pem"].startswith("-----BEGIN CERTIFICATE-----"))

        # Also test full Android Boot v4 wrapper extraction
        with tempfile.TemporaryDirectory() as tmp:
            boot_path = Path(tmp) / "boot_b.img"
            hdr = bytearray(4096)
            struct.pack_into("<8sIIII", hdr, 0, b"ANDROID!", len(fake_kernel), 0, 0x22000168, 1584)
            struct.pack_into("<I", hdr, 40, 4)
            boot_path.write_bytes(bytes(hdr) + fake_kernel)

            out_pem = Path(tmp) / "out.pem"
            argv_backup = sys.argv
            try:
                sys.argv = ["extract_boot_signing_cert.py", "--input", str(boot_path), "--output-pem", str(out_pem)]
                rc = extract_boot_signing_cert.main()
            finally:
                sys.argv = argv_backup
            self.assertEqual(rc, 0)
            self.assertEqual(certificate_der(out_pem), der)


if __name__ == "__main__":
    unittest.main()
