#!/usr/bin/env python3
"""Extract metadata-only stock module ABI baseline (.modinfo + __versions CRCs) from .ko files.

Designed to run directly on-device (e.g., Android Termux Python 3) with zero external
dependencies. Outputs ONLY symbol names, CRCs, and vermagic metadata — never binary code.
"""
import argparse
import json
import platform
import struct
import sys
from pathlib import Path

ELF_MAGIC = b"\x7fELF"
ELFCLASS64 = 2
ELFDATA2LSB = 1
MODVERSION_ENTRY_SIZE = 64  # 8-byte unsigned long crc + 56-byte char name[56] on 64-bit Linux


def parse_ko_sections(data: bytes) -> dict[str, bytes]:
    """Parse 64-bit little-endian ELF section headers and return requested sections."""
    if len(data) < 64 or data[:4] != ELF_MAGIC:
        raise ValueError("Not an ELF file")
    if data[4] != ELFCLASS64 or data[5] != ELFDATA2LSB:
        raise ValueError("Only 64-bit little-endian ELF (.ko) is supported")

    e_shoff = struct.unpack_from("<Q", data, 40)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", data, 58)
    if e_shoff == 0 or e_shnum == 0 or e_shstrndx >= e_shnum:
        raise ValueError("Missing ELF section header table")

    shstr_off = e_shoff + e_shstrndx * e_shentsize
    _, _, _, _, shstr_file_off, shstr_size = struct.unpack_from("<IIQQQQ", data, shstr_off)
    shstrtab = data[shstr_file_off : shstr_file_off + shstr_size]

    wanted = {".modinfo", "__versions"}
    sections: dict[str, bytes] = {}
    for idx in range(e_shnum):
        off = e_shoff + idx * e_shentsize
        sh_name, _, _, _, sh_offset, sh_size = struct.unpack_from("<IIQQQQ", data, off)
        end = shstrtab.find(b"\x00", sh_name)
        name = shstrtab[sh_name : end if end != -1 else None].decode("utf-8", errors="replace")
        if name in wanted:
            sections[name] = data[sh_offset : sh_offset + sh_size]
    return sections


def parse_modinfo(raw: bytes) -> dict[str, str]:
    info: dict[str, str] = {}
    for chunk in raw.split(b"\x00"):
        if b"=" not in chunk:
            continue
        key, val = chunk.split(b"=", 1)
        k = key.decode("utf-8", errors="replace")
        v = val.decode("utf-8", errors="replace")
        if k in ("vermagic", "depends", "name", "intree", "scmversion"):
            info[k] = v
    return info


def parse_versions(raw: bytes) -> dict[str, str]:
    imports: dict[str, str] = {}
    count = len(raw) // MODVERSION_ENTRY_SIZE
    for i in range(count):
        crc, raw_name = struct.unpack_from("<Q56s", raw, i * MODVERSION_ENTRY_SIZE)
        sym = raw_name.split(b"\x00", 1)[0].decode("utf-8", errors="replace").strip()
        if sym:
            imports[sym] = f"0x{crc & 0xFFFFFFFF:08x}"
    return imports


def extract_module_metadata(ko_path: Path, base_dir: Path) -> dict:
    data = ko_path.read_bytes()
    sections = parse_ko_sections(data)
    modinfo = parse_modinfo(sections.get(".modinfo", b""))
    imports = parse_versions(sections.get("__versions", b""))
    rel = ko_path.relative_to(base_dir).as_posix()
    return {
        "module": rel,
        "vermagic": modinfo.get("vermagic", ""),
        "depends": modinfo.get("depends", ""),
        "imported_symbols": imports,
    }


def extract_directory(modules_dir: Path) -> dict:
    ko_files = sorted(modules_dir.rglob("*.ko"))
    modules = []
    errors = []
    vermagics: set[str] = set()
    total_imports = 0

    for ko in ko_files:
        try:
            entry = extract_module_metadata(ko, modules_dir)
            modules.append(entry)
            if entry["vermagic"]:
                vermagics.add(entry["vermagic"])
            total_imports += len(entry["imported_symbols"])
        except (OSError, ValueError, struct.error) as exc:
            errors.append({"module": ko.relative_to(modules_dir).as_posix(), "error": str(exc)})

    return {
        "schema_version": 1,
        "modules_dir": str(modules_dir),
        "kernel_release": platform.release(),
        "module_count": len(modules),
        "unreadable_or_error_count": len(errors),
        "total_imported_symbols": total_imports,
        "distinct_vermagics": sorted(vermagics),
        "modules": modules,
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--modules-dir",
        default="/vendor_dlkm/lib/modules",
        help="Directory containing stock .ko kernel modules",
    )
    parser.add_argument(
        "--output",
        required=True,
        help="Output JSON path for metadata-only stock ABI baseline",
    )
    args = parser.parse_args()

    modules_dir = Path(args.modules_dir)
    if not modules_dir.is_dir():
        print(f"ERROR: modules directory not found: {modules_dir}", file=sys.stderr)
        return 1

    baseline = extract_directory(modules_dir)
    out_path = Path(args.output)
    out_path.write_text(json.dumps(baseline, indent=2) + "\n", encoding="utf-8")

    print(
        f"Extracted {baseline['module_count']} modules "
        f"({baseline['total_imported_symbols']} symbol imports, "
        f"{baseline['unreadable_or_error_count']} errors) -> {out_path}"
    )
    if baseline["distinct_vermagics"]:
        print("Distinct vermagics:")
        for vm in baseline["distinct_vermagics"]:
            print(f"  - {vm}")
    return 0 if baseline["module_count"] > 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
