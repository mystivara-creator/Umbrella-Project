#!/usr/bin/env python3
"""Regression tests for provider-aware stock module ABI comparison."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_stock_module_abi import audit, compare, normalize_modules


class StockModuleAbiTests(unittest.TestCase):
    def test_match_and_mismatch(self):
        baseline = {"modules": [
            {"module": "vendor/mhi_dev_dtr.ko", "vermagic": "6.6.118-4k",
             "imported_symbols": {"mhi_queue_buf": "0x201ac5db", "unknown": "0x00000001"}}
        ]}
        result = compare(baseline, {"mhi_queue_buf": {("drivers/bus/mhi/host/mhi", "0x56e4f3df")}})
        self.assertEqual(result["counts"]["crc_mismatch"], 1)
        self.assertEqual(result["counts"]["missing_export"], 1)
        self.assertFalse(result["compatible"])

    def test_duplicate_providers_different_crc_are_ambiguous(self):
        baseline = {"modules": [{"module": "hidp.ko",
                                 "imported_symbols": {"l2cap_conn_get": "0xe0fa0035"}}]}
        result = compare(baseline, {"l2cap_conn_get": {
            ("net/bluetooth/bluetooth", "0xe0fa0035"),
            ("net/bluetooth/bluetooth", "0xa991844b")}})
        self.assertEqual(result["counts"]["ambiguous_export"], 1)

    def test_duplicate_providers_same_crc_are_not_ambiguous(self):
        baseline = {"modules": [{"module": "a.ko", "imported_symbols": {"foo": "0x12345678"}}]}
        result = compare(baseline, {"foo": {("vmlinux", "0x12345678"),
                                           ("drivers/example", "0x12345678")}})
        self.assertTrue(result["compatible"])

    def test_metadata_and_missing_export_source_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "baseline.json").write_text(json.dumps(
                {"modules": [{"module": "a.ko",
                              "imported_symbols": {"foo": "0x12345678"}}]}))
            (base / "Module.symvers").write_text(
                "0x12345678\tfoo\tdrivers/example\tEXPORT_SYMBOL\n")
            report = audit(base / "baseline.json", base)
            self.assertFalse(report["compatible"])
            self.assertFalse(report["export_sources_present"]["gki.Module.symvers"])

    def test_empty_baseline_rejected(self):
        with self.assertRaises(ValueError):
            normalize_modules({"modules": []})
        with self.assertRaises(ValueError):
            compare({"modules": [{"module": "empty.ko", "imported_symbols": {}}]}, {})

    def test_provider_groups_and_conflicting_input_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "baseline.json").write_text(json.dumps({"modules": [
                {"module": "vendor/mhi_dev_dtr.ko", "imported_symbols": {
                    "mhi_queue_buf": "0x201ac5db"}},
                {"module": "system/hidp.ko", "imported_symbols": {
                    "l2cap_conn_get": "0xe0fa0035"}}]}))
            (base / "gki.Module.symvers").write_text(
                "0xe0fa0035\tl2cap_conn_get\tnet/bluetooth/bluetooth\tEXPORT_SYMBOL\n")
            (base / "Module.symvers").write_text(
                "0xa991844b\tl2cap_conn_get\tnet/bluetooth/bluetooth\tEXPORT_SYMBOL\n"
                "0x56e4f3df\tmhi_queue_buf\tdrivers/bus/mhi/host/mhi\tEXPORT_SYMBOL\n")
            report = audit(base / "baseline.json", base)
            self.assertFalse(report["compatible"])
            self.assertEqual(report["counts"]["ambiguous_export"], 1)
            self.assertEqual(report["crc_mismatches_by_provider"], {
                "drivers/bus/mhi/host/mhi": {"import_count": 1,
                    "symbols": ["mhi_queue_buf"], "consumers": ["vendor/mhi_dev_dtr.ko"]}})
            self.assertEqual(report["ambiguous_export_sources"]["l2cap_conn_get"], [
                {"source": "gki.Module.symvers", "module": "net/bluetooth/bluetooth", "crc": "0xe0fa0035"},
                {"source": "Module.symvers", "module": "net/bluetooth/bluetooth", "crc": "0xa991844b"}])
            json.dumps(report)  # Reports must remain directly serializable.

    def test_malformed_baseline_rejected(self):
        with self.assertRaises(ValueError):
            normalize_modules({"modules": [{"module": "broken.ko"}]})

    def test_extract_stock_module_abi_round_trip(self):
        import struct
        from extract_stock_module_abi import extract_directory

        shstrtab = b"\x00.shstrtab\x00.modinfo\x00__versions\x00"
        modinfo = b"vermagic=6.6.118-android15-8-maybe-dirty-4k SMP preempt mod_unload modversions aarch64\x00depends=sched-walt\x00"
        versions = (
            struct.pack("<Q56s", 0x12345678, b"module_layout")
            + struct.pack("<Q56s", 0xDEADBEEF, b"walt_sym")
        )

        ehdr_size = 64
        off_shstr = ehdr_size
        off_modinfo = off_shstr + len(shstrtab)
        off_versions = off_modinfo + len(modinfo)
        pad = (8 - (off_versions + len(versions)) % 8) % 8
        e_shoff = off_versions + len(versions) + pad

        e_ident = b"\x7fELF" + bytes([2, 1, 1, 0]) + b"\x00" * 8
        ehdr = e_ident + struct.pack(
            "<HHIQQQIHHHHHH", 1, 183, 1, 0, 0, e_shoff, 0, ehdr_size, 0, 0, 64, 4, 1
        )
        sh_null = struct.pack("<IIQQQQIIQQ", 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
        sh_str = struct.pack("<IIQQQQIIQQ", 1, 3, 0, 0, off_shstr, len(shstrtab), 0, 0, 1, 0)
        sh_mod = struct.pack("<IIQQQQIIQQ", 11, 1, 2, 0, off_modinfo, len(modinfo), 0, 0, 1, 0)
        sh_ver = struct.pack("<IIQQQQIIQQ", 20, 1, 2, 0, off_versions, len(versions), 0, 0, 8, 0)
        ko_bytes = ehdr + shstrtab + modinfo + versions + (b"\x00" * pad) + sh_null + sh_str + sh_mod + sh_ver

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            mod_dir = base / "modules"
            mod_dir.mkdir()
            (mod_dir / "sample.ko").write_bytes(ko_bytes)
            baseline = extract_directory(mod_dir)
            self.assertEqual(baseline["module_count"], 1)
            self.assertEqual(baseline["total_imported_symbols"], 2)
            self.assertEqual(
                baseline["modules"][0]["imported_symbols"],
                {"module_layout": "0x12345678", "walt_sym": "0xdeadbeef"},
            )
            res = compare(
                baseline,
                {
                    "module_layout": {("vmlinux", "0x12345678")},
                    "walt_sym": {("sched-walt", "0xdeadbeef")},
                },
            )
            self.assertTrue(res["compatible"])
            self.assertEqual(res["counts"]["matched"], 2)

    def test_gki_only_mode_ignores_proprietary_vendor_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "baseline.json").write_text(json.dumps({
                "stock_vmlinux_symbols": ["module_layout"],
                "modules": [{
                    "module": "audio_pkt_dlkm.ko",
                    "imported_symbols": {
                        "module_layout": "0x12345678",
                        "gpr_send_pkt": "0x3baa8e9e",
                    },
                }]
            }))
            (base / "gki.Module.symvers").write_text(
                "0x12345678\tmodule_layout\tvmlinux\tEXPORT_SYMBOL\n"
            )
            report = audit(base / "baseline.json", base, gki_only=True)
            self.assertEqual(report["mode"], "gki_vmlinux_only")
            self.assertTrue(report["compatible"])
            self.assertEqual(report["counts"]["matched"], 1)
            self.assertEqual(report["counts"]["missing_export"], 0)

    def test_gki_only_mode_fails_on_dropped_vmlinux_export_and_missing_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            # Dropping a stock vmlinux export MUST fail with missing_export (no false-pass)
            (base / "baseline.json").write_text(json.dumps({
                "stock_vmlinux_symbols": ["module_layout", "printk"],
                "modules": [{
                    "module": "sample.ko",
                    "imported_symbols": {
                        "module_layout": "0x12345678",
                        "printk": "0x92997ed8",
                    },
                }]
            }))
            (base / "gki.Module.symvers").write_text(
                "0x12345678\tmodule_layout\tvmlinux\tEXPORT_SYMBOL\n"
            )
            report = audit(base / "baseline.json", base, gki_only=True)
            self.assertFalse(report["compatible"])
            self.assertEqual(report["counts"]["matched"], 1)
            self.assertEqual(report["counts"]["missing_export"], 1)

            # Baseline lacking stock_vmlinux_symbols MUST fail closed
            (base / "legacy.json").write_text(json.dumps({
                "modules": [{"module": "sample.ko", "imported_symbols": {"module_layout": "0x12345678"}}]
            }))
            with self.assertRaisesRegex(ValueError, "stock_vmlinux_symbols"):
                audit(base / "legacy.json", base, gki_only=True)

    def test_gzipped_baseline_supported(self):
        import gzip
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            payload = json.dumps({
                "stock_vmlinux_symbols": ["module_layout"],
                "modules": [{"module": "sample.ko", "imported_symbols": {"module_layout": "0x12345678"}}]
            }).encode("utf-8")
            gz_path = base / "baseline.json.gz"
            gz_path.write_bytes(gzip.compress(payload))
            (base / "gki.Module.symvers").write_text(
                "0x12345678\tmodule_layout\tvmlinux\tEXPORT_SYMBOL\n"
            )
            report = audit(gz_path, base, gki_only=True)
            self.assertTrue(report["compatible"])
            self.assertEqual(report["counts"]["matched"], 1)


if __name__ == "__main__":
    unittest.main()

