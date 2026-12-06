#!/usr/bin/env python3
"""Unit tests for Umbrella-CoreFlow v1 capability contract and KMI-safe GKI patch."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import setup_kleaf_workspace  # noqa: E402
import validate_coreflow_contract  # noqa: E402


class CoreFlowContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.contract = json.loads(
            (ROOT / "interfaces/coreflow-capabilities.v1.json").read_text(encoding="utf-8")
        )
        self.patch_path = ROOT / "patches/common_kernel/0002-umbrella-coreflow-capabilities-sysfs.patch"
        self.patch_text = self.patch_path.read_text(encoding="utf-8")
        self.kernel_config_text = (
            ROOT / "config/kernel/umbrella-gki.fragment"
        ).read_text(encoding="utf-8")

    def validate(self, contract=None, patch_text=None, kernel_config_text=None) -> None:
        validate_coreflow_contract.validate_contract_and_patch(
            contract if contract is not None else self.contract,
            patch_text if patch_text is not None else self.patch_text,
            kernel_config_text if kernel_config_text is not None else self.kernel_config_text,
        )

    def test_contract_and_patch_pass_kmi_safety_gate(self) -> None:
        self.validate()

    def test_rejects_writable_sysfs_or_exported_symbol_in_patch(self) -> None:
        bad_export = self.patch_text + "\n+EXPORT_SYMBOL_GPL(umbrella_kobj);\n"
        with self.assertRaises(ValueError):
            self.validate(patch_text=bad_export)

        bad_rw = self.patch_text.replace("__ATTR_RO(version)", "__ATTR_RW(version)")
        with self.assertRaises(ValueError):
            self.validate(patch_text=bad_rw)

    def test_rejects_public_header_or_defconfig_modification(self) -> None:
        bad_hdr = self.patch_text + "\n--- a/include/linux/sched.h\n+++ b/include/linux/sched.h\n"
        with self.assertRaises(ValueError):
            self.validate(patch_text=bad_hdr)

    def test_rejects_module_sig_protect_policy_drift(self) -> None:
        bad_contract = copy.deepcopy(self.contract)
        bad_contract["compatibility_invariants"]["module_sig_protect_policy"] = "enabled"
        with self.assertRaisesRegex(ValueError, "stock vendor-module compatibility policy"):
            self.validate(contract=bad_contract)

        bad_config = self.kernel_config_text.replace(
            "# CONFIG_MODULE_SIG_PROTECT is not set",
            "CONFIG_MODULE_SIG_PROTECT=y",
        )
        with self.assertRaisesRegex(ValueError, "explicitly disable"):
            self.validate(kernel_config_text=bad_config)

    def test_rejects_premature_flash_approval_in_contract(self) -> None:
        bad = copy.deepcopy(self.contract)
        bad["safety"]["flash_approved"] = True
        with self.assertRaises(ValueError):
            self.validate(contract=bad)

    def test_rejects_undocumented_sysfs_key_schema_drift(self) -> None:
        target = '+\t\t"ksu_builtin=%d\\n",'
        self.assertIn(target, self.patch_text)
        drifted = self.patch_text.replace(
            target,
            '+\t\t"ksu_builtin=%d\\n"\n+\t\t"rogue_undocumented_key=1\\n",',
        )
        with self.assertRaisesRegex(ValueError, "Schema drift"):
            self.validate(patch_text=drifted)

    def test_patch_applies_cleanly_and_idempotently_to_upstream_makefile_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "common"
            (repo / "drivers/misc").mkdir(parents=True)
            (repo / "drivers/misc/Makefile").write_text(
                "obj-$(CONFIG_TPS6594_ESM)\t+= tps6594-esm.o\n"
                "obj-$(CONFIG_TPS6594_PFSM)\t+= tps6594-pfsm.o\n"
                "obj-$(CONFIG_UID_SYS_STATS)\t+= uid_sys_stats.o\n"
                "obj-$(CONFIG_PKVM_SMC_FILTER)  += pkvm-smc/\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
            subprocess.run(["git", "add", "."], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "fixture"], cwd=repo, check=True)

            umbrella_stub = Path(tmp) / "umbrella"
            pdir = umbrella_stub / "patches/common_kernel"
            pdir.mkdir(parents=True)
            (pdir / self.patch_path.name).write_text(self.patch_text, encoding="utf-8")

            first = setup_kleaf_workspace.apply_component_patches(umbrella_stub, "common_kernel", repo)
            second = setup_kleaf_workspace.apply_component_patches(umbrella_stub, "common_kernel", repo)
            self.assertEqual(len(first), 1)
            self.assertEqual(len(second), 1)
            self.assertTrue((repo / "drivers/misc/umbrella_coreflow.c").is_file())


if __name__ == "__main__":
    unittest.main()
