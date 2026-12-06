#!/usr/bin/env python3
"""Validate Umbrella-CoreFlow v1 contract, KMI safety and stock-module policy."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = ROOT / "interfaces/coreflow-capabilities.v1.json"
PATCH_PATH = ROOT / "patches/common_kernel/0002-umbrella-coreflow-capabilities-sysfs.patch"
KERNEL_CONFIG_PATH = ROOT / "config/kernel/umbrella-gki.fragment"

FORBIDDEN_PATCH_PATH_PREFIXES = (
    "include/",
    "arch/arm64/configs/",
    "android/abi_gki_",
)
FORBIDDEN_PATCH_TOKENS = (
    "EXPORT_SYMBOL",
    "EXPORT_SYMBOL_GPL",
    "__ATTR_RW",
    "DEVICE_ATTR_RW",
    "CLASS_ATTR_RW",
    "kobj_attribute_rw",
)


def validate_contract_and_patch(
    contract: dict, patch_text: str, kernel_config_text: str
) -> None:
    if contract.get("schema_version") != 1:
        raise ValueError("Expected coreflow-capabilities schema_version == 1")

    device = contract.get("device", {})
    if device.get("codename") != "kunzite" or device.get("board") != "parrot":
        raise ValueError("Unexpected device identity in CoreFlow capability contract")
    if device.get("kmi_family") != "android15-6.6" or device.get("kmi_generation") != 8:
        raise ValueError("Unexpected KMI target in CoreFlow capability contract")

    sysfs = contract.get("sysfs", {})
    if sysfs.get("root") != "/sys/kernel/umbrella":
        raise ValueError("Unexpected sysfs root")
    if sysfs.get("permissions") != "0444" or sysfs.get("write_endpoints_exposed") is not False:
        raise ValueError("Umbrella capability sysfs contract must be strictly read-only (0444)")

    kmi = contract.get("kmi_invariants", {})
    if (
        kmi.get("kmi_safe") is not True
        or kmi.get("modifies_gki_defconfig") is not False
        or kmi.get("modifies_public_headers") is not False
        or kmi.get("exports_added") != 0
    ):
        raise ValueError("CoreFlow capability contract violates KMI-safety invariants")

    compatibility = contract.get("compatibility_invariants", {})
    if (
        compatibility.get("module_sig_protect_policy")
        != "disabled_for_stock_vendor_module_compatibility"
        or compatibility.get("patch_preserves_module_sig_protect_policy") is not True
        or compatibility.get("kernel_config_fragment") != "config/kernel/umbrella-gki.fragment"
    ):
        raise ValueError("CoreFlow contract does not preserve the stock vendor-module compatibility policy")

    disabled_marker = "# CONFIG_MODULE_SIG_PROTECT is not set"
    if not re.search(r"(?m)^# CONFIG_MODULE_SIG_PROTECT is not set\s*$", kernel_config_text):
        raise ValueError(
            "Kernel config must explicitly disable CONFIG_MODULE_SIG_PROTECT for the stock vendor-module policy"
        )
    if re.search(r"(?m)^CONFIG_MODULE_SIG_PROTECT=y\s*$", kernel_config_text):
        raise ValueError("Conflicting CONFIG_MODULE_SIG_PROTECT=y in kernel config")
    if disabled_marker not in kernel_config_text:
        raise ValueError("Explicit stock vendor-module compatibility policy marker is missing")

    safety = contract.get("safety", {})
    if (
        safety.get("kernel_dependency_required") is not False
        or safety.get("coreflow_dependency_required") is not False
        or safety.get("fail_closed_on_missing_node") is not True
        or safety.get("hardware_boot_tested") is not False
        or safety.get("flash_approved") is not False
    ):
        raise ValueError("CoreFlow capability contract violates fail-closed safety invariants")

    gki_caps = contract.get("gki_capabilities", [])
    if not isinstance(gki_caps, list) or not gki_caps:
        raise ValueError("gki_capabilities must be a non-empty list")

    touched_paths = re.findall(r"^\+\+\+ b/(.+)$", patch_text, flags=re.MULTILINE)
    if not touched_paths:
        raise ValueError("Capabilities patch does not modify or create any files")
    for path in touched_paths:
        if path.startswith(FORBIDDEN_PATCH_PATH_PREFIXES):
            raise ValueError(f"KMI-safety violation: patch touches forbidden path {path}")
        if path == "config/kernel/umbrella-gki.fragment":
            raise ValueError("CoreFlow source patch must not change the stock vendor-module trust config")

    added_lines = [
        line[1:]
        for line in patch_text.splitlines()
        if line.startswith("+") and not line.startswith("+++")
    ]
    added_blob = "\n".join(added_lines)
    for token in FORBIDDEN_PATCH_TOKENS:
        if token in added_blob:
            raise ValueError(f"KMI/read-only safety violation: patch contains {token}")
    if "CONFIG_MODULE_SIG_PROTECT" in added_blob:
        raise ValueError("CoreFlow source patch must not mutate module signature policy")

    contract_keys: set[str] = set()
    for cap in gki_caps:
        key = cap.get("key")
        if not isinstance(key, str) or not key:
            raise ValueError("Capability entry missing key")
        if key in contract_keys:
            raise ValueError(f"Duplicate capability key '{key}' in contract")
        contract_keys.add(key)

    emitted_keys = set(re.findall(r'"([a-z0-9_]+)=[^"\n]*\\n"', added_blob))
    missing_in_patch = sorted(contract_keys - emitted_keys)
    if missing_in_patch:
        raise ValueError(
            f"Capability key(s) declared in contract missing from sysfs patch: {', '.join(missing_in_patch)}"
        )
    undocumented_in_contract = sorted(emitted_keys - contract_keys)
    if undocumented_in_contract:
        raise ValueError(
            f"Schema drift: sysfs patch emits key(s) not declared in contract: {', '.join(undocumented_in_contract)}"
        )


def main() -> None:
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    patch_text = PATCH_PATH.read_text(encoding="utf-8")
    kernel_config_text = KERNEL_CONFIG_PATH.read_text(encoding="utf-8")
    validate_contract_and_patch(contract, patch_text, kernel_config_text)
    print(
        "Umbrella-CoreFlow v1 contract & KMI-safe patch: PASS "
        f"({len(contract['gki_capabilities'])} GKI keys, "
        f"{len(contract.get('vendor_runtime_discovery', []))} vendor discovery entries; "
        "stock vendor-module policy consistent; hardware boot & flash NOT approved)"
    )


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"CoreFlow contract validation FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
